"""Entity references in the TEI: every `@ref` resolves, and every `#mz` link is
re-derived from the store on each `validate` run."""
from __future__ import annotations

from pathlib import Path

import pytest
from test_entities import entry
from test_generate import ruled

from harness.validate import RESP_RANKS, validate

TEI_NS = "http://www.tei-c.org/ns/1.0"


def page(root: Path, ref: str, body: str) -> Path:
    p = root / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc><titleStmt><title>t</title>'
        f"</titleStmt><publicationStmt><p>p</p></publicationStmt>"
        f"<sourceDesc><p>s</p></sourceDesc></fileDesc></teiHeader>"
        f"<text><body>{body}</body></text></TEI>", encoding="utf-8")
    return p


def gate(root: Path, ref: str = "1-021", body: str = "") -> list[str]:
    p = page(root, ref, f'<pb n="1"/><!-- opens: indented -->{body}')
    return validate(p, ctx={"root": str(root), "page_ref": ref,
                            "expected_folio": None, "folio_basis": ""}).errors


def worklist(root: Path, body: str) -> list[str]:
    p = page(root, "1-021", f'<pb n="1"/><!-- opens: indented -->{body}')
    return validate(p, ctx={"root": str(root), "page_ref": "1-021",
                            "expected_folio": None, "folio_basis": ""}).worklist


def seeded(root: Path, *, review="ed", auto=True, form="Markova"):
    entry(root, "place:markova", review=review, aliases=[(form, auto)])


# ------------------------------------------------------- referential integrity

def test_a_ref_that_resolves_is_accepted(tmp_path):
    seeded(tmp_path)
    assert not gate(tmp_path, body='<p>At <name type="toponym" '
                                   'ref="place:markova">Markova</name>.</p>')


def test_a_ref_to_nothing_is_refused(tmp_path):
    seeded(tmp_path)
    assert any("resolves to nothing" in e for e in
               gate(tmp_path, body='<p><rs ref="place:nowhere">x</rs></p>'))


def test_a_type_that_contradicts_the_class_is_refused(tmp_path):
    seeded(tmp_path)
    assert any("is about the wrong entity" in e for e in
               gate(tmp_path, body='<p><name type="event" '
                                   'ref="place:markova">Markova</name></p>'))


def test_an_untyped_name_may_still_carry_a_ref(tmp_path):
    """The class does not fill in a missing type: only a reader of the page can."""
    seeded(tmp_path)
    assert not gate(tmp_path, body='<p><name ref="place:markova">M</name></p>')


def test_an_rs_needs_a_ref(tmp_path):
    seeded(tmp_path)
    assert any("carries no @ref" in e for e in
               gate(tmp_path, body="<p><rs>Markova</rs></p>"))


def test_an_rs_carries_no_type(tmp_path):
    """The class is already the ref's prefix."""
    seeded(tmp_path)
    assert any("carries no @type here" in e for e in
               gate(tmp_path, body='<p><rs type="toponym" '
                                   'ref="place:markova">M</rs></p>'))


def test_a_ruled_name_is_admitted_at_a_geographic_class(tmp_path):
    seeded(tmp_path)
    assert not gate(tmp_path, body='<p><name type="toponym" '
                                   'ref="place:markova" resp="#mz">Markova'
                                   "</name></p>")


def test_a_ruled_name_is_refused_outside_the_geographic_classes(tmp_path):
    """`<name>` asserts a proper noun; outside geography an alias can be a common
    noun, and a rule may write only `<rs>`."""
    entry(tmp_path, "people:chukchi", review="ed",
          aliases=[("Reindeer people", True)])
    assert any("not a geographic class" in e for e in
               gate(tmp_path, body='<p><name type="ethnonym" '
                                   'ref="people:chukchi" resp="#mz">Reindeer '
                                   "people</name></p>"))


def test_a_human_may_still_mark_a_name_outside_geography(tmp_path):
    """The refusal is about the rank, not the tag. An `#llm` link re-derives from
    `rulings/entity_link`, so the reading is a row there."""
    entry(tmp_path, "people:chukchi", review="ed",
          aliases=[("Reindeer people", True)])
    ruled(tmp_path, "entity_link", "mz_1-021_l1 | Reindeer people | people:chukchi")
    assert not gate(tmp_path, body='<p><name type="ethnonym" '
                                   'ref="people:chukchi" resp="#llm">Reindeer '
                                   "people</name></p>")


def test_a_ruled_name_re_derives_like_any_other_ruled_link(tmp_path):
    seeded(tmp_path, form="Markovo")
    assert any("no longer derives" in e for e in
               gate(tmp_path, body='<p><name type="toponym" '
                                   'ref="place:markova" resp="#mz">Markova'
                                   "</name></p>"))


def test_a_link_to_an_unapproved_entry_is_a_worklist_line_not_an_error(tmp_path):
    seeded(tmp_path, review="mz")
    assert any("not approved" in w for w in
               worklist(tmp_path, '<p><rs ref="place:markova" '
                                  'resp="#llm">Markova</rs></p>'))


# ------------------------------------------------ #mz, re-derived every run

def test_the_rank_is_declared(tmp_path):
    assert "#mz" in RESP_RANKS


def test_a_ruled_link_the_store_still_supports_passes(tmp_path):
    seeded(tmp_path)
    assert not gate(tmp_path, body='<p><rs ref="place:markova" '
                                   'resp="#mz">Markova</rs></p>')


def test_a_ruled_link_fails_when_the_alias_is_removed(tmp_path):
    seeded(tmp_path, form="Markovo")
    assert any("no longer derives" in e for e in
               gate(tmp_path, body='<p><rs ref="place:markova" '
                                   'resp="#mz">Markova</rs></p>'))


@pytest.mark.parametrize("review, right, wrong", [("mz", "#llm", "#mz"), ("ed", "#mz", "#llm")])
def test_a_rules_link_has_the_rank_its_entrys_approval_gives_it(tmp_path, review, right, wrong):
    seeded(tmp_path, review=review)
    body = '<p><rs ref="place:markova" resp="{}">Markova</rs></p>'
    assert not gate(tmp_path, body=body.format(right))
    assert any(f"gives this link {right}" in e for e in gate(tmp_path, body=body.format(wrong)))


def test_a_ruled_link_fails_when_the_form_becomes_ambiguous(tmp_path):
    """Including links written before the second entity existed."""
    seeded(tmp_path)
    entry(tmp_path, "water:markova", aliases=[("Markova", True)])
    assert any("ambiguous" in e for e in
               gate(tmp_path, body='<p><rs ref="place:markova" '
                                   'resp="#mz">Markova</rs></p>'))


# ------------------------------------------------------------ disambiguation

def _two_markovas(root: Path, review: str = "ed") -> None:
    seeded(root)
    entry(root, "water:markova", review=review, aliases=[("Markova", False)])


def test_a_ruled_disambiguation_the_store_supports_passes(tmp_path):
    _two_markovas(tmp_path)
    assert not gate(tmp_path, body='<p><rs ref="disambig:markova" '
                                   'resp="#mz">Markova</rs></p>')


def test_a_disambiguation_resolves_to_nothing_once_the_collision_is_gone(
        tmp_path):
    """The card is derived, and exists only while two entities claim the form."""
    seeded(tmp_path)
    assert any("resolves to nothing" in e for e in
               gate(tmp_path, body='<p><rs ref="disambig:markova" '
                                   'resp="#mz">Markova</rs></p>'))


def test_an_unapproved_claim_makes_no_disambiguation(tmp_path):
    _two_markovas(tmp_path, review="mz")
    assert any("resolves to nothing" in e for e in
               gate(tmp_path, body='<p><rs ref="disambig:markova" '
                                   'resp="#mz">Markova</rs></p>'))


def test_a_word_card_link_rests_on_the_cards_approval(tmp_path):
    """An unapproved member does not withhold the link to a card file; an unapproved
    card does."""
    from test_entities import _word

    entry(tmp_path, "place:markova")
    entry(tmp_path, "river:markovka", review="mz")
    _word(tmp_path, "markova", "place:markova river:markovka",
          [("Markova", ""), ("Markovka", "")])
    body = '<p><rs ref="disambig:markova" resp="#mz">Markovka</rs></p>'
    assert not gate(tmp_path, body=body)
    _word(tmp_path, "markova", "place:markova river:markovka",
          [("Markova", ""), ("Markovka", "")], review="mz")
    assert any("not every claimant of 'Markovka'" in e for e in
               gate(tmp_path, body=body))


def test_a_word_card_form_is_not_judged_by_its_lower_case(tmp_path):
    """`Raven` is the card's, at the card's approval, whatever a member's `raven` stands at."""
    from test_entities import _word

    entry(tmp_path, "being:raven")
    entry(tmp_path, "taxon:corvus-corax", review="mz", aliases=[("raven", True)])
    _word(tmp_path, "raven", "being:raven taxon:corvus-corax", [("Raven", "")])
    assert not gate(tmp_path, body='<p><rs ref="disambig:raven" resp="#mz">Raven</rs></p>')


def test_a_ruled_disambiguation_is_once_a_page(tmp_path):
    _two_markovas(tmp_path)
    body = ('<p><rs ref="disambig:markova" resp="#mz">Markova</rs> and '
            '<rs ref="disambig:markova" resp="#mz">Markova</rs></p>')
    assert any("once a page" in e for e in gate(tmp_path, body=body))


def test_a_ruled_disambiguation_must_be_on_a_contested_spelling(tmp_path):
    _two_markovas(tmp_path)
    assert any("not one of the contested spellings" in e for e in
               gate(tmp_path, body='<p><rs ref="disambig:markova" '
                                   'resp="#mz">Anadyr</rs></p>'))


def test_a_disambiguation_is_never_a_name(tmp_path):
    _two_markovas(tmp_path)
    assert any("never a proper noun" in e for e in
               gate(tmp_path, body='<p><name ref="disambig:markova" '
                                   'resp="#llm">Markova</name></p>'))


def test_a_ruled_link_fails_when_the_form_is_only_a_suggestion(tmp_path):
    seeded(tmp_path, auto=False)
    assert any("needs a reader, not a rule" in e for e in
               gate(tmp_path, body='<p><rs ref="place:markova" '
                                   'resp="#mz">Markova</rs></p>'))


def test_a_ruled_link_fails_when_its_text_no_longer_matches(tmp_path):
    seeded(tmp_path)
    assert any("no longer derives" in e for e in
               gate(tmp_path, body='<p><rs ref="place:markova" '
                                   'resp="#mz">Anadyr</rs></p>'))


def test_a_ruled_link_fails_when_the_store_resolves_the_form_elsewhere(tmp_path):
    seeded(tmp_path)
    entry(tmp_path, "water:anadyr", aliases=[("Anadyr", True)])
    assert any("the store now resolves" in e for e in
               gate(tmp_path, body='<p><rs ref="place:markova" '
                                   'resp="#mz">Anadyr</rs></p>'))


def test_an_already_linked_span_is_not_also_counted_as_unlinked():
    """An unlinked hit in `entity occurrences` means work outstanding."""
    from lxml import etree

    from harness.entities import _unlinked_text
    body = etree.fromstring(
        '<body><p>At <rs ref="place:markova">Markova</rs> and at Markova.</p></body>')
    sought, shown = _unlinked_text(body)
    assert sought.count("Markova") == 1
    assert shown == "At Markova and at Markova."
    assert len(sought) == len(shown)


def test_no_tier1_span_may_claim_the_rule_applied_rank(tmp_path):
    """A rule may say what a string refers to, never what a glyph is."""
    seeded(tmp_path)
    p = page(tmp_path, "1-021",
             '<pb n="1"/><!-- opens: indented -->'
             '<p><foreign xml:lang="ckt" resp="#mz">a</foreign></p>')
    rep = validate(p, ctx={"root": str(tmp_path), "page_ref": "1-021",
                           "expected_folio": None, "folio_basis": ""})
    assert any("No rule may originate" in e for e in rep.errors)


# ---------------------------------------- the compositor's hyphen and the word's

def _idx(root: Path):
    from harness.entities import alias_index, load
    return alias_index(load(root))


def test_a_break_hyphen_is_read_off_its_position(tmp_path):
    """`joined_words` puts a broken word whole on the line it began, hyphen kept. So
    the compositor's hyphen is in a line's last word; anywhere else it is the word's
    own."""
    from harness.entities import match
    seeded(tmp_path, form="Chukchee")
    idx = _idx(tmp_path)

    broke, = match("among the Chuk-chee\nof the coast", idx)
    assert (broke["form"], broke["broken"], broke["hyphenated"]) == (
        "Chukchee", True, False)

    mid, = match("among the Chuk-chee of the coast", idx)
    assert (mid["form"], mid["broken"], mid["hyphenated"]) == (
        "Chukchee", False, True)


def test_trailing_punctuation_does_not_move_the_hyphen_off_the_line_end(tmp_path):
    """The join takes the next line's whole first token: `chee,` or `chee.`"""
    from harness.entities import match
    seeded(tmp_path, form="Chukchee")
    idx = _idx(tmp_path)
    for tail in (",", ".", ".”", ";"):
        hit, = match(f"among the Chuk-chee{tail}\nThe coast", idx)
        assert hit["broken"] is True, tail


def test_a_form_the_store_hyphenates_never_reaches_the_test(tmp_path):
    """A word that broke at its own hyphen, `Sredne-` / `Kolymsk`, is rejoined as the
    store spells it and matches exactly."""
    from harness.entities import match
    seeded(tmp_path, form="Sredne-Kolymsk")
    hit, = match("at Sredne-Kolymsk\nand beyond", _idx(tmp_path))
    assert (hit["hyphenated"], hit["broken"]) == (False, False)


def test_a_break_hyphen_no_longer_withholds_the_rule_s_link(tmp_path):
    from harness.entities import auto_forms, match, rule_links
    seeded(tmp_path, form="Chukchee")
    idx = _idx(tmp_path)
    hits = match("among the Chuk-chee\nof the coast", idx)
    assert [h["form"] for h in rule_links(hits, auto_forms(idx))] == ["Chukchee"]


def test_a_caller_that_flattens_the_page_gets_the_conservative_answer(tmp_path):
    """Losing the line breaks costs a question, not a wrong link."""
    from harness.entities import match
    seeded(tmp_path, form="Chukchee")
    hit, = match("among the Chuk-chee of the coast", _idx(tmp_path))
    assert hit["hyphenated"] is True and hit["auto"] is False


def test_occurrences_reads_the_same_page_the_generator_did(tmp_path):
    """`occurrences` must keep the line breaks, or a word the generator links comes
    back as a hyphenated candidate."""
    from harness.entities import load, occurrences
    seeded(tmp_path, form="Chukchee")
    p = page(tmp_path, "1-021",
             '<pb n="1"/><p>among the Chuk-chee\nof the coast</p>')
    assert p.exists()
    got = occurrences(["place:markova"], ["1-021"], load(tmp_path), tmp_path)
    assert [r["hyphenated"] for r in got["place:markova"]["unlinked"]] == [False]


def test_a_mention_keeps_the_links_in_the_prose_around_it(tmp_path):
    """The window is the page's words, though a linked span is not counted again."""
    from harness.entities import load, occurrences
    seeded(tmp_path, form="Markova")
    page(tmp_path, "1-021",
         '<pb n="1"/><p>The name of the <rs ref="people:x">Oˊmok</rs> is derived '
         'from Markova, and <rs ref="place:markova">Markova</rs> again.</p>')
    got = occurrences(["place:markova"], ["1-021"], load(tmp_path), tmp_path)
    rows = got["place:markova"]["unlinked"]
    assert len(rows) == 1 and len(got["place:markova"]["linked"]) == 1
    assert rows[0]["before"] == "The name of the Oˊmok is derived from"
    assert rows[0]["match"] == "Markova"
    assert rows[0]["after"] == ", and Markova again."


def test_a_form_is_not_found_across_a_link(tmp_path):
    from harness.entities import load, occurrences
    seeded(tmp_path, form="Large River")
    page(tmp_path, "1-021", '<pb n="1"/><p>Large <rs ref="people:x">Anui</rs> River</p>')
    got = occurrences(["place:markova"], ["1-021"], load(tmp_path), tmp_path)
    assert got["place:markova"]["unlinked"] == []


# ------------------------------------------------------------- the case ladder

def test_a_row_is_reached_by_every_case_above_it(tmp_path):
    """`Sables` opening a sentence needs no row of its own."""
    from harness.entities import match
    seeded(tmp_path, form="sables")
    idx = _idx(tmp_path)
    for page_text in ("counted sables by doublescores",
                      "Sables were counted by doublescores",
                      "SABLES WERE COUNTED"):
        hit, = match(page_text, idx)
        assert (hit["form"], hit["auto"]) == ("sables", True), page_text


def test_the_ladder_never_descends(tmp_path):
    """A capitalized row is a proper name: the rule of `lookup._resolve_cased`."""
    from harness.entities import match
    seeded(tmp_path, form="Chukchee")
    assert match("the chukchee of the coast", _idx(tmp_path)) == []


def test_a_shape_the_ladder_cannot_rank_is_reached_only_as_itself(tmp_path):
    """`Brown Bear` at 1-184 is the river Keiˊñu-weˊem and not the animal;
    `_case_rank` returns None for it."""
    from harness.entities import match
    seeded(tmp_path, form="brown bear")
    idx = _idx(tmp_path)
    assert [h["text"] for h in match("a brown bear on the shore", idx)] == [
        "brown bear"]
    assert [h["text"] for h in match("Brown bear tracks", idx)] == ["Brown bear"]
    assert match("up the Brown Bear to its head", idx) == []


def test_sentence_initial_is_ambiguous_where_a_capitalized_row_exists(tmp_path):
    """The bird `raven` and the personage `Raven` both reach the `Raven` that opens a
    sentence. The capital there is no evidence, so the exact row does not win."""
    from harness.entities import match
    entry(tmp_path, "taxon:corvus-corax", aliases=[("raven", True)])
    entry(tmp_path, "being:raven", aliases=[("Raven", True)])
    idx = _idx(tmp_path)

    opening, = match("Raven first made the world", idx)
    assert opening["auto"] is False
    assert sorted(opening["ids"]) == ["being:raven", "taxon:corvus-corax"]

    # Mid-sentence the question never arises: only one spelling is present.
    medial, = match("a raven flew over", idx)
    assert (medial["ids"], medial["auto"]) == (["taxon:corvus-corax"], True)


def test_two_rows_raising_to_one_variant_leave_it_contested(tmp_path):
    """The same where neither row is the page's own spelling."""
    from harness.entities import match
    entry(tmp_path, "place:markova", aliases=[("sable", True)])
    entry(tmp_path, "taxon:sable", aliases=[("Sable", True)])
    hit, = match("SABLE was counted", _idx(tmp_path))
    assert hit["auto"] is False
    assert sorted(hit["ids"]) == ["place:markova", "taxon:sable"]


def test_one_entity_reaching_a_spelling_twice_is_one_claimant(tmp_path):
    """Two rows of one entity are no ambiguity; the row at the page's own case decides
    the mode."""
    from harness.entities import match
    entry(tmp_path, "taxon:ursus-arctos",
          aliases=[("brown bears", True), ("Brown bears", "once")])
    hit, = match("Brown bears are met on the seashore", _idx(tmp_path))
    assert (hit["ids"], hit["auto"], hit["form"]) == (
        ["taxon:ursus-arctos"], True, "Brown bears")
    assert hit["scope"] == "first"


def test_a_tier1_form_is_not_raised_into_a_glyph_nobody_set(tmp_path):
    """`_raise_case` refuses a non-ASCII letter because `ɪ` U+026A uppercases to a
    letter the keying spec does not contain. Capitalizing touches only the `v`, so
    that rung stays."""
    from harness.lookup import case_variants
    assert case_variants("vaˊɪrgɪt") == ["vaˊɪrgɪt", "Vaˊɪrgɪt"]
    assert case_variants("markova") == ["markova", "Markova", "MARKOVA"]
