"""The one resolver (`harness/targets.py`): what a marked reference points at, as an id
and never an address. The reading view and the joined TEI both ask it."""
from __future__ import annotations

from harness import targets
from harness.targets import Targets

TOC = [{"id": "chVI", "level": 1, "chapter": "VI", "title": "Hunting"},
       {"id": "chVI.1", "level": 2, "chapter": "VI", "title": "Seals"},
       {"id": "n4", "level": 2, "number": "4", "title": "Tale"}]


def _targets(**kw) -> Targets:
    base = {
        "names": frozenset(), "pats": {}, "by_plate": {}, "by_number": {},
        "numbered": {}, "here": {},
        "plates": frozenset(), "figures": frozenset(), "plate_captions": {},
        "figures_on": lambda leaf: (), "captions_on": lambda leaf: (),
        "toc": lambda: TOC, "level": 2}
    folios = kw.pop("folios", {})
    return Targets(**{**base, "folios": lambda: folios, **kw})


def _h(kind, number, plate="", **kw):
    return {"kind": kind, "number": number, "plate": plate, **kw}


def test_a_folio_is_the_leaf_its_strongest_witness_names():
    t = _targets(folios={45: [{"ref": "1-067", "witness": "tei"},
                              {"ref": "1-068", "witness": "running-title"}]})
    assert t.folio(45) == ("1-067", "")
    assert t.folio("45") == ("1-067", "")


def test_two_leaves_claiming_one_folio_equally_are_not_chosen_between():
    t = _targets(folios={45: [{"ref": "1-067", "witness": "tei"},
                              {"ref": "1-068", "witness": "tei"}]})
    ref, why = t.folio(45)
    assert ref is None and "1-067" in why and "1-068" in why


def test_a_folio_nothing_witnesses_says_so():
    ref, why = _targets().folio(999)
    assert ref is None and "999" in why


def test_a_chapter_is_found_by_its_roman_in_any_case_and_never_a_section():
    assert _targets().chapter("vi")["id"] == "chVI"
    assert _targets().chapter("XL") is None


def test_a_number_two_parts_have_is_the_citing_pages_or_the_part_named():
    toc = [{"id": f"p{n}", "level": 1, "chapter": "V", "part": n, "counted_in": n}
           for n in (1, 2)]
    t = _targets(toc=lambda: toc)
    assert t.where(_h("chapter", "V"), "2-017") == ("p2", "")
    assert t.where(_h("chapter", "V", part="I"), "2-017") == ("p1", "")
    assert t.chapter("V") is None


def test_a_chapter_numbered_through_the_book_is_found_from_any_part():
    assert _targets().where(_h("chapter", "VI"), "3-017") == ("chVI", "")


def test_a_text_is_found_by_the_number_the_book_prints_at_the_run_level():
    assert _targets().text("4")["id"] == "n4"
    assert _targets(level=1).text("4") is None


def test_a_figure_answers_with_its_boxes_and_its_label():
    t = _targets(by_number={"44": [{"ref": "1-100", "key": "001",
                                    "keys": ["001", "002"]}]})
    got = t.picture(_h("figure", "44"))
    assert got["pairs"] == ["1-100/001", "1-100/002"]
    assert got["label"] == "Fig. 44" and got["why"] == ""


def test_a_number_the_book_does_not_print_is_refused_with_its_reason():
    got = _targets(figures=frozenset({"1"})).picture(_h("figure", "525"))
    assert got["pairs"] == [] and got["state"] == "outside the book's numbers"


def test_where_names_the_id_of_each_kind():
    t = _targets(folios={45: [{"ref": "1-067", "witness": "tei"}]},
                 by_number={"44": [{"ref": "1-100", "key": "001", "keys": ["001"]}]},
                 by_plate={"I": {"ref": "1-049", "keys": ["002", "001"]}})
    assert t.where(_h("page", "45"), "1-031") == ("leaf-1-067", "")
    assert t.where(_h("chapter", "VI"), "1-031") == ("chVI", "")
    assert t.where(_h("text", "4"), "1-031") == ("n4", "")
    assert t.where(_h("commentary", "21", text="4"), "1-031") == ("c-n4-21", "")
    assert t.where(_h("plate", "I"), "1-031") == ("plate-I", "")
    assert t.where(_h("figure", "44"), "1-031") == ("fig-1-100-001", "")
    assert t.where(_h("note", "2"), "1-031") == ("note-1-031-2", "")


def test_where_gives_the_reason_and_no_id():
    ident, why = _targets().where(_h("chapter", "XL"), "1-031")
    assert ident == "" and "XL" in why


def test_an_id_is_one_xml_can_hold():
    from lxml import etree
    for ident in ("leaf-1-067", targets.note_id("1-031", "2"), targets.plate_id("XXVII"),
                  targets.figure_id("1-100/001"), targets.commentary_id("n4", "21"),
                  targets.entity_id("place:uelen")):
        etree.fromstring(f'<a xml:id="{ident}"/>')


def test_a_plates_figure_is_the_box_the_editor_numbered():
    """Plate V has two pictures over one caption that numbers neither."""
    boxes = {"1-123": [{"n": None, "zone_ids": ["fig_1-123_001", "fig_1-123_002"],
                        "caption": "Chukchee driving Reindeer."}]}
    of = {"by_plate": {"V": {"ref": "1-123", "keys": ["001", "002"]}},
          "figures_on": boxes.get}
    h = _h("figure", "2", "V")
    assert _targets(**of).where(h, "1-224")[0] == ""
    t = _targets(**of, numbered={("1-123", "2"): ["002"]})
    assert t.where(h, "1-224") == ("fig-1-123-002", "")
    assert t.picture(h)["caption"] == "Chukchee driving Reindeer."


def test_a_reference_ruled_on_its_page_means_what_the_ruling_says():
    h = _h("commentary", "4", text="4")
    t = _targets(here={("1-283", "№ 4, note 4"): "note-1-276-4"})
    assert t.where(h, "1-283") == ("note-1-276-4", "")
    assert t.where(h, "1-284") == ("c-n4-4", "")


def test_a_text_named_with_its_note_is_that_text_whatever_its_number_alone_means():
    t = _targets(here={("1-201", "№ 4"): "none"})
    assert t.where(_h("text", "4"), "1-201") == ("n4", "")
