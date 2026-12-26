"""A Tier-1 span with neither a linked gloss nor a typed name or entity over it.

It warns and never errors: the book does leave forms bare, and a model may not write a
gloss the page does not carry.
"""
from __future__ import annotations

from pathlib import Path

from test_entities import entry
from test_entity_links import page

from harness.validate import validate

CKT = 'xml:lang="ckt" resp="#llm"'


def warns(root: Path, body: str) -> list[str]:
    p = page(root, "1-021", f'<pb n="1"/><!-- opens: indented -->{body}')
    return validate(p, ctx={"root": str(root), "page_ref": "1-021",
                            "expected_folio": None, "folio_basis": ""}).warnings


def unglossed(root: Path, body: str) -> int:
    p = page(root, "1-021", f'<pb n="1"/><!-- opens: indented -->{body}')
    return validate(p, ctx={"root": str(root), "page_ref": "1-021",
                            "expected_folio": None,
                            "folio_basis": ""}).metrics["tier1_unglossed"]


def test_a_bare_form_with_nowhere_to_go_warns(tmp_path):
    got = warns(tmp_path, f"<p>the seal <foreign {CKT}>kełiˊlın</foreign></p>")
    assert any("neither glossed nor identified" in w for w in got)
    assert unglossed(tmp_path,
                     f"<p>the seal <foreign {CKT}>kełiˊlın</foreign></p>") == 1


def test_a_glossed_term_does_not_warn(tmp_path):
    """`@target` links them; standing side by side does not (`ids.page_glossary`)."""
    body = (f'<p><term {CKT} xml:id="term-1-021-1">Elveˊek</term> '
            '(<gloss target="#term-1-021-1">"one hind-leg in white stocking"'
            "</gloss>)</p>")
    assert not any("neither glossed" in w for w in warns(tmp_path, body))


def test_a_term_beside_an_unlinked_gloss_still_warns(tmp_path):
    """The same page with the `@target` left off."""
    body = (f'<p><term {CKT} xml:id="term-1-021-1">Elveˊek</term> '
            '(<gloss>"one hind-leg in white stocking"</gloss>)</p>')
    assert any("neither glossed" in w for w in warns(tmp_path, body))


def test_a_name_with_an_approved_type_does_not_warn(tmp_path):
    """A glossed name is a `<term>` round a `<name>`, so the outer element must find
    the inner."""
    for body in (f'<p><name {CKT} type="toponym">Uweˊlen</name></p>',
                 f'<p><term {CKT}><name type="toponym">Uweˊlen</name>'
                 "</term></p>"):
        assert not any("neither glossed" in w for w in warns(tmp_path, body))


def test_an_untyped_name_still_warns(tmp_path):
    """"A name of some kind" tells a reader nothing about a native word. Elsewhere an
    untyped name is only counted (`names_untyped`)."""
    body = f"<p><name {CKT}>Uweˊlen</name></p>"
    assert any("neither glossed" in w for w in warns(tmp_path, body))


def test_an_entity_ref_over_the_span_does_not_warn(tmp_path):
    """An `<rs>` carries no `@type`; its class is the ref's prefix."""
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", True)])
    body = ('<p><rs ref="place:uelen" resp="#mz">'
            f"<foreign {CKT}>Uweˊlen</foreign></rs></p>")
    assert not any("neither glossed" in w for w in warns(tmp_path, body))


def test_a_re_mention_of_a_glossed_form_does_not_warn(tmp_path):
    """`1-101` glosses `qeˊñu` in one item and uses it inside another item's
    gloss."""
    body = (f'<p><term {CKT} xml:id="term-1-021-1">qeˊñu</term> '
            '(<gloss target="#term-1-021-1">"brown"</gloss>). '
            f'<term {CKT} xml:id="term-1-021-2">Meiˊñɪ-qeˊñu</term> '
            '(<gloss target="#term-1-021-2">"very much '
            f"<foreign {CKT}>qeˊñu</foreign>\"</gloss>)</p>")
    assert not any("neither glossed" in w for w in warns(tmp_path, body))


def test_the_relief_is_case_sensitive(tmp_path):
    """Whether two settings are one word is not this gate's to judge."""
    body = (f'<p><term {CKT} xml:id="term-1-021-1">qeˊñu</term> '
            '(<gloss target="#term-1-021-1">"brown"</gloss>). '
            f"<foreign {CKT}>Qeˊñu</foreign></p>")
    assert any("neither glossed" in w for w in warns(tmp_path, body))


def test_a_lexicon_entry_does_not_satisfy_the_gate(tmp_path):
    """The gate asks whether this page says anything about the form, and must not go
    quiet as the lexicon fills."""
    (tmp_path / "edition" / "lexicon").mkdir(parents=True)
    (tmp_path / "edition" / "lexicon" / "kelilin.md").write_text(
        "# kełiˊlın\n\n- status: proposed\n- since: 1-021\n\n"
        "## editor's note\n\nThe ringed seal.\n", encoding="utf-8")
    got = warns(tmp_path, f"<p>the seal <foreign {CKT}>kełiˊlın</foreign></p>")
    assert any("neither glossed nor identified" in w for w in got)


def test_the_warning_never_becomes_an_error(tmp_path):
    p = page(tmp_path, "1-021",
             f'<pb n="1"/><!-- opens: indented --><p><foreign {CKT}>'
             f"kełiˊlın</foreign> <foreign {CKT}>uˊᵋnel</foreign></p>")
    rep = validate(p, ctx={"root": str(tmp_path), "page_ref": "1-021",
                           "expected_folio": None, "folio_basis": ""})
    assert rep.metrics["tier1_unglossed"] == 2
    assert not any("neither glossed" in e for e in rep.errors)
