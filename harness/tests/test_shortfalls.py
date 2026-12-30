"""What a finished book leaves out line after line (`harness/shortfalls.py`): links that stop
short, names left bare, and paragraphs run on."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from harness import issue_rounds as R
from harness import proof_page, shortfalls
from harness import translation as T
from harness.tests.test_entities import entry
from harness.tests.test_issues import M, book  # noqa: F401

HEAD = '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body><pb n="9"/>'
END = "</body></text></TEI>"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "prose_langs": ["en"], "native_langs": ["ckt"]}))
    entry(tmp_path, "river:kolyma", canonical="Kolyma")
    entry(tmp_path, "people:even", canonical="Even")
    entry(tmp_path, "taxon:ursus", canonical="Ursus")
    entry(tmp_path, "taxon:lagopus", canonical="Ptarmigan")
    entry(tmp_path, "people:chukchi", canonical="Chukchi")
    return tmp_path


def page(root: Path, ref: str, inside: str) -> None:
    (root / "tei").mkdir(exist_ok=True)
    (root / "tei" / f"chukchi-{ref}.xml").write_text(HEAD + inside + END, encoding="utf-8")


def said(root: Path, *refs: str) -> dict[str, dict]:
    return {f"{r['kind']} {r['said']}": r for r in shortfalls.names(root, [*refs])}


def link(ref: str, words: str) -> str:
    return f'<rs ref="{ref}">{words}</rs>'


KOLYMA = link("river:kolyma", "Kolyma")


def test_a_link_on_part_of_a_longer_name(root):
    page(root, "1-021", f"<p>On the {KOLYMA} River, and the Lower {KOLYMA}.</p>"
                        f"<p>The {KOLYMA} froze. In {KOLYMA} it snowed, Nobody came.</p>")
    got = said(root, "1-021")
    assert {*got} == {"short Kolyma River", "short Lower Kolyma"}
    assert got["short Kolyma River"]["ids"] == ["river:kolyma"]
    assert got["short Kolyma River"]["at"] == [
        ("1-021", "On the **Kolyma River**, and the Lower Kolyma.")]


def test_a_people_and_one_of_its_men_are_two_names(root):
    page(root, "1-021", f"<p>Told by the {link('people:chukchi', 'Chukchi')} Vatel.</p>")
    assert said(root, "1-021") == {}


def test_a_name_with_no_link_on_a_page_that_links_it_nowhere(root):
    page(root, "1-021", f"<p>The {KOLYMA} froze. The Kolyma is long.</p>")
    page(root, "1-022", "<p>Down the Kolyma they went.</p><head>THE KOLYMA</head>")
    got = said(root, "1-021", "1-022")
    assert {*got} == {"bare Kolyma"}
    assert (got["bare Kolyma"]["places"], got["bare Kolyma"]["linked"]) == (1, 1)
    assert got["bare Kolyma"]["at"][0][0] == "1-022"


def test_an_entry_the_book_never_links_is_found_by_its_title(root):
    page(root, "1-021", "<p>They ate one Ptarmigan.</p>")
    assert {*said(root, "1-021")} == {"bare Ptarmigan"}


def test_a_word_is_no_name_for_its_letters_alone(root):
    page(root, "1-021", "<p>They even slept. Even now they sleep. “Even so,” he said.</p>")
    assert said(root, "1-021") == {}


def test_a_plural_is_the_name(root):
    page(root, "1-021", f"<p>A {link('taxon:ursus', 'bear')} came.</p>")
    page(root, "1-022", "<p>Two bears came.</p>")
    assert {*said(root, "1-021", "1-022")} == {"bare bears"}


def test_a_translated_page_is_gone_through_in_its_english(root):
    page(root, "1-021", f"<p>На {link('river:kolyma', 'Колымѣ')} рѣкѣ.</p>")
    page_ = root / "tei" / "chukchi-1-021.xml"
    el, = T.blocks(page_)
    (root / T.DIR).mkdir(parents=True)
    T.path_for(root, "1-021").write_text(json.dumps({"ref": "1-021", "units": [
        {"src": T.key(el), "kind": "p", "en": "On the {{Колымѣ|Kolyma}} River."}]}))
    assert said(root, "1-021")["short Kolyma River"]["at"] == [
        ("1-021.1", "On the **Kolyma River**.")]
    assert proof_page.blocks("1-021", root)[1] == \
        "English 1-021.1: On the [Kolyma](river:kolyma) River."


def test_two_marks_of_one_word_take_its_mentions_in_order(root):
    page(root, "1-021", f"<p>Воронъ {link('taxon:ursus', 'онъ')} и {link('people:even', 'онъ')}.</p>")
    el, = T.blocks(root / "tei" / "chukchi-1-021.xml")
    (root / T.DIR).mkdir(parents=True)
    T.path_for(root, "1-021").write_text(json.dumps({"ref": "1-021", "units": [
        {"src": T.key(el), "kind": "p", "en": "{{онъ|One}} and {{онъ|another}}."}]}))
    assert proof_page.blocks("1-021", root)[1] == \
        "English 1-021.1: [One](taxon:ursus) and [another](people:even)."


# --- a paragraph run on ---------------------------------------------------------------------

ALTO = ('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Tags>'
        '<OtherTag ID="BT1" LABEL="MarginTextZone-Notes"/></Tags><Layout>'
        '<Page WIDTH="1000" HEIGHT="1000"><PrintSpace HPOS="0" VPOS="0" WIDTH="1000" '
        'HEIGHT="1000">{}</PrintSpace></Page></Layout></alto>')


def keyed(root: Path, lines: list[tuple[int, str]]) -> None:
    """A note's lines, each by where it begins, 30 px tall."""
    out = "".join(
        f'<TextLine ID="l{n}" HPOS="{x}" VPOS="{100 + 40 * n}" WIDTH="{800 - x}" HEIGHT="30">'
        f'<String CONTENT="{t}"/></TextLine>' for n, (x, t) in enumerate(lines))
    for store, inside in (("ocr", f'<TextBlock ID="b">{out}</TextBlock>'),
                          ("zones", '<TextBlock ID="z" HPOS="0" VPOS="90" WIDTH="900" '
                                    f'HEIGHT="{40 * len(lines) + 20}" TAGREFS="BT1"/>')):
        (root / "gt" / store).mkdir(parents=True, exist_ok=True)
        (root / "gt" / store / "chukchi-1-021.xml").write_text(ALTO.format(inside))


LINES = [(160, "¹ The sun is a man."), (100, "He is old."), (160, "The moon is a man too,"),
         (100, "and he is young."), (160, "small letters open nothing"), (100, "at all.")]


def test_a_line_set_in_that_the_page_opens_nothing_at(root):
    keyed(root, LINES)
    page(root, "1-021", '<note n="1">The sun is a man. He is old. The moon is a man too, and he '
                        "is young. small letters open nothing at all.</note>")
    row, = shortfalls.set_in(root, ["1-021"])
    assert (row["line"], row["zone"], row["heights"]) == (2, "MarginTextZone-Notes", 2.0)
    assert row["text"] == "The moon is a man too,"


def test_a_paragraph_the_page_opens_is_none(root):
    keyed(root, LINES[:4])
    page(root, "1-021", '<note n="1"><p>The sun is a man. He is old.</p>'
                        "<p>The moon is a man too, and he is young.</p></note>")
    assert shortfalls.set_in(root, ["1-021"]) == []


# --- the round ------------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_batch_of_names_gives_each_its_places(book, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(R, "FILES", tmp_path / "scratch")
    entry(book, "being:dog", canonical="Dog")
    page(book, "1-021", f"<p>The {link('being:dog', 'dog')} barked.</p>")
    page(book, "1-022", "<p>A dog came.</p>")
    R.queue(book, R.cut(book, "r1", "names", ["1-021", "1-022"], M))
    b = R.claim(book, "r1")
    text = Path(b["read"]).read_text(encoding="utf-8")
    assert b["agent"] == "list-reader"
    assert "# A name with no link" in text
    assert "## dog: 1 place, being:dog; a link 1 times\n- 1-022: A **dog** came." in text
