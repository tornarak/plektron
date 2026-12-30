"""Which work a printed siglum names.

`Nelson` is a man and a book, so `auto_forms` withholds a link. A locator attached to
the name makes it a citation, and the rule links the work.

Every string below is one the corpus prints. `test_citations.py` is about the parse
behind `apparatus authority`, not this rule.
"""
from __future__ import annotations

from conftest import patterns_of

from harness import citations

CHUKCHEE = patterns_of("bogoras-chukchee")

#: A name with one work, one whose works are told apart by volume, and two by short title.
ROWS = [
    {"name": "Nelson", "volume": None, "short_title": None, "key": "nelson1899"},
    {"name": "Hooper", "volume": None, "short_title": None, "key": "hooper1853"},
    {"name": "Dall", "volume": "I", "short_title": None, "key": "dall1870"},
    {"name": "Dall", "volume": "II", "short_title": None, "key": "dall1877"},
    {"name": "Boas", "volume": None, "short_title": "Central Eskimo",
     "key": "boas1888"},
    {"name": "Boas", "volume": None, "short_title": "Baffin-Land Eskimo",
     "key": "boas1901"},
    {"name": "Hough", "volume": None, "short_title": "Armour", "key": "hough1892"},
    {"name": "Hough", "volume": None, "short_title": "Lamp", "key": "hough1895"},
]


def cited(after: str, name: str = "Nelson") -> str:
    return citations.cited(name, after, ROWS, CHUKCHEE)


# ------------------------------------------------------- the locator is the fact

def test_a_page_locator_makes_it_a_citation():
    assert cited(", pp. 27, 28.") == "nelson1899"
    assert cited(", p. 229.") == "nelson1899"


def test_a_plate_or_a_figure_is_a_locator_too():
    """A plate number may be arabic or roman."""
    assert cited(", Plate LXXVI, Fig. 1, p. 208.") == "nelson1899"
    assert cited(", Lamp, Plate 15, Fig. 3.", "Hough") == "hough1895"


def test_a_name_with_no_locator_is_the_man():
    assert cited(" gives for the large village only 13 houses") == ""
    assert cited("’s fellow-travellers, says") == ""


def test_a_full_stop_ends_the_citation():
    """After the stop, the figure named is this book's own."""
    assert cited(". Fig. 22, b, shows a sled from Indian Point") == ""


def test_a_sentence_that_reaches_a_locator_is_still_a_sentence():
    """Only citation furniture may stand between name and locator, and a lower-case `and`
    is not that."""
    assert cited(" and Kroeber; for instance, compare Fig. 199, a", "Boas") == ""


# ------------------------------------------------ which work, where there are two

def test_a_volume_tells_two_works_apart():
    assert cited(", I, p. 375.", "Dall") == "dall1870"
    assert cited(" II, p. 12.", "Dall") == "dall1877"


def test_a_short_title_tells_two_works_apart():
    assert cited(", Central Eskimo, p. 537.", "Boas") == "boas1888"
    assert cited(", Baffin-Land Eskimo, Fig. 44, a", "Boas") == "boas1901"


def test_a_short_title_by_itself_is_the_work_where_a_page_follows():
    """`Boas … (Central Eskimo, p. 581)`, 3-128: the author stands further back."""
    assert cited(", p. 581).", "Central Eskimo") == "boas1888"
    assert cited(" of America", "Central Eskimo") == ""


def test_a_possessive_carries_a_short_title():
    """`in Boas’s Central Eskimo, p. 569` (1-358)."""
    assert cited("’s Central Eskimo, p. 569", "Boas") == "boas1888"


def test_several_works_and_no_discriminator_refuses():
    assert cited(", p. 88.", "Boas") == ""


def test_a_discriminator_the_store_does_not_hold_refuses():
    """The book prints `Hough, Armor`; `Authorities Quoted` has `Armour`."""
    assert cited(", Armor, p. 634.", "Hough") == ""


def test_an_unlisted_title_cannot_change_a_decided_answer():
    """The store lists no short title for Hooper, and the name alone names one work."""
    assert cited(", Ten Months among the Tents of the Tuski, p. 100.",
                 "Hooper") == "hooper1853"


def test_op_cit_is_citation_furniture():
    assert cited(" (op. cit., p. 12) mentions", "Hooper") == "hooper1853"


def test_a_name_the_table_does_not_hold_resolves_to_nothing():
    assert citations.cited("Kroeber", ", p. 12.", ROWS, CHUKCHEE) == ""


# ------------------------------------------------------- the second lookup

def test_the_work_must_be_one_entry():
    store = {
        "source:nelson-1899": {"authority": "nelson1899", "review": "ed"},
        "source:draft": {"authority": "dall1870", "review": "mz"},
        "source:one": {"authority": "boas1888", "review": "ed"},
        "source:two": {"authority": "boas1888", "review": "ed"},
        "source:late": {"authority": "nelson1899", "review": "mz"},
    }
    assert citations.work_of("nelson1899", store) == "source:nelson-1899"
    assert citations.work_of("dall1870", store) == "source:draft"
    assert citations.work_of("boas1888", store) == ""
    assert citations.work_of("hooper1853", store) == ""
