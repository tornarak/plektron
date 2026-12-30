"""What `corpus normalize` reads, and what it leaves to other checks."""
import unicodedata

import pytest

from harness import normalize
from harness.tests.test_generate import lines_at, stores

NYRON = unicodedata.normalize("NFD", "Ӈy̆rón’s custom")


@pytest.fixture
def book(tmp_path):
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["They came in the spring."]))])
    (tmp_path / "edition").mkdir(exist_ok=True)
    return tmp_path


def marks(root) -> list[str]:
    return [h["path"] for h in normalize.scan(root)["unlicensed_marks"]]


def test_the_joined_book_is_not_read_beside_its_pages(book):
    """It is made of them and of the edition's own words, which gave 500 false alarms."""
    (book / "tei").mkdir(exist_ok=True)
    for name in ("book.xml", "chukchi-1-021.xml"):
        (book / "tei" / name).write_text(f"<p>{NYRON}</p>", encoding="utf-8")
    assert marks(book) == ["tei/chukchi-1-021.xml"]


def test_an_english_title_is_the_editions_own_spelling(book):
    toc = book / "edition" / "toc.json"
    toc.write_text(f'{{\n"title_en": "{NYRON}"\n}}', encoding="utf-8")
    assert marks(book) == []
    toc.write_text(f'{{\n"title": "{NYRON}"\n}}', encoding="utf-8")
    assert marks(book) == ["edition/toc.json"]


def test_a_captions_layout_is_no_double_space_and_one_inside_it_is(book):
    (book / "tei").mkdir(exist_ok=True)
    (book / "tei" / "chukchi-1-021.xml").write_text(
        "<p>\n<figDesc>      Fig. 1. A  sled.</figDesc>\n</p>", encoding="utf-8")
    assert [h["token"] for h in normalize.scan(book)["spacing_offenders"]] == ["A"]
