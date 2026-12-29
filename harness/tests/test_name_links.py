"""A surname's link takes in the names and title printed before it.

`W. H. Dall`, `Mr. Alexander Axelrod`, `Dr. Franz Boas`: the alias is the
surname, and the link widens leftward over what the entry itself says the man
is called — a person's heading, a source's author in the bibliography — in the
entry's order, and over a title from `config/titles.txt` in front of that. It is
done in `entities.match`, so the generator that places a link and `validate`
that re-derives it read one rule.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_entities import entry
from test_entity_links import gate

from harness import entities as E


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "titles.txt").write_text(
        "# titles\nMr.\nDr.\nMajor\nChief Officer\n", encoding="utf-8")
    entry(tmp_path, "person:dall", canonical="William Healey Dall",
          aliases=[("Dall", True)])
    entry(tmp_path, "person:pavlutsky", canonical="Pavlutsky",
          aliases=[("Pavlutsky", True)])
    entry(tmp_path, "person:melikoff", canonical="D. I. Melikoff",
          aliases=[("Melikoff", True)])
    entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    return tmp_path


def linked(root: Path, text: str) -> list[str]:
    idx = E.alias_index(E.load(root))
    return [h["text"] for h in E.match(text, idx)]


def test_initials_and_a_title_join_the_link(root):
    assert linked(root, "as W. H. Dall says") == ["W. H. Dall"]
    assert linked(root, "Dr. William Dall") == ["Dr. William Dall"]
    assert linked(root, "Major Pavlutsky was killed") == ["Major Pavlutsky"]


def test_an_initial_the_entry_does_not_have_stops_the_widening(root):
    """`N. Dyachkoff` against Grigory: the print's slip, or another man."""
    entry(root, "person:dyachkoff", canonical="Grigory Dyachkov",
          aliases=[("Dyachkoff", True)])
    assert linked(root, "N. Dyachkoff writes") == ["Dyachkoff"]
    assert linked(root, "G. Dyachkoff writes") == ["G. Dyachkoff"]


def test_names_out_of_the_entrys_order_are_not_taken(root):
    assert linked(root, "H. W. Dall") == ["W. Dall"]


def test_a_word_not_on_the_list_is_no_title(root):
    assert linked(root, "Messrs. Pavlutsky and Dall") == ["Pavlutsky", "Dall"]
    assert linked(root, "Compare Dall") == ["Dall"]


def test_the_widening_goes_one_line_back_and_stays_off_the_hit_before(root):
    """1-080 breaks `W. H. / Gilder`."""
    assert linked(root, "W. H.\nDall") == ["W. H.\nDall"]
    assert linked(root, "W.\nH.\nDall") == ["H.\nDall"]
    assert linked(root, "Markova Dall") == ["Markova", "Dall"]


def test_the_first_half_of_a_longer_name_links_nothing(root):
    """`Spider-Woman` (2-056) is no spider; `Markova-fair` still names the village."""
    assert linked(root, "The Markova-Woman descends") == []
    assert linked(root, "at the Markova-fair") == ["Markova"]


def test_a_place_never_widens(root):
    assert linked(root, "Mr. Markova") == ["Markova"]


def test_a_source_widens_by_its_author(root):
    entry(root, "source:schrenck-1899", canonical="Schrenck, II",
          extra="- authority: schrenck1899\n", aliases=[("Schrenck", True)])
    (root / "edition" / "authorities.json").write_text(json.dumps({"authorities": [
        {"key": "schrenck1899", "author": "Leopold von Schrenck"}]}), encoding="utf-8")
    assert linked(root, "L. Schrenck, II") == ["L. Schrenck"]


def test_validate_re_derives_a_widened_link(root):
    body = '<p>as <rs ref="person:dall" resp="#mz">W. H. Dall</rs> says</p>'
    assert not [e for e in gate(root, body=body) if "person:dall" in e]


def test_i_and_j_are_one_initial(root):
    """`D. I.` and `D. J. Melikoff`, `Mr. I.` and `Mr. J. Kelly`: one man each."""
    assert linked(root, "D. J. Melikoff writes") == ["D. J. Melikoff"]



def test_a_forms_card_names_the_entries_that_claim_it(root):
    """The road from a word to the thing it names: `Kavraˊlɪn` on a page links
    the Kavralit, and its lexicon card says so. The case ladder reaches the card's
    capitalised form from a lower-case row, as it reaches the page's."""
    from harness.web.edition import _named
    entry(root, "people:kavralit", canonical="Kavraˊlɪt",
          aliases=[("kavraˊlɪn", True, "ckt")])
    got = _named(root, "Kavraˊlɪn", "/edition")
    assert [(n["id"], n["url"]) for n in got] == [
        ("people:kavralit", "/edition/entity/people/kavralit")]
    assert _named(root, "nothing", "/edition") == []
