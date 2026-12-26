"""The one text: words joined, corrected and accounted for (`docs/text.md`)."""
from __future__ import annotations

import copy

import pytest

from harness.context import tier1_terms
from harness.detectors import _is_listed
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd
from harness.text import Book, raw_lines, unaccounted

REF = "1-048"


def _page(root, texts, label="MainZone-P"):
    stores(root, REF, [(label, lines_at(texts))])
    return Book(root)


def _words(page, block=0):
    return [w["text"] for w in page["blocks"][block]["words"]]


def _rule(root, name, header, row):
    d = root / "rulings"
    d.mkdir(exist_ok=True)
    n = header.count("|") - 1
    (d / name).write_text(f"{header}\n{'|---' * n}|\n{row}\n", encoding="utf-8")


def test_a_word_cut_by_the_line_is_one_word_that_knows_both_its_places(tmp_path):
    """The book spells `reindeer` whole elsewhere, which is what closes the hyphen."""
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["the reindeer ran home."]))])
    page = _page(tmp_path, ["they drove the rein-", "deer away."]).page(REF)
    assert _words(page) == ["they", "drove", "the", "reindeer", "away."]
    w = page["blocks"][0]["words"][3]
    assert w["join"] == "joined" and [p[2] for p in w["at"]] == ["rein-", "deer"]
    assert unaccounted(page, raw_lines(REF, tmp_path)) == []


def test_a_hyphen_nobody_can_settle_stays(tmp_path):
    page = _page(tmp_path, ["they drove the zorb-", "quax away."]).page(REF)
    assert "zorb-quax" in _words(page)


def test_a_word_cut_by_the_page_turn_is_on_the_page_it_starts_on(tmp_path):
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["a reindeer. They drove rein-"]))])
    stores(tmp_path, "1-046", [("MainZone-P", lines_at(["one reindeer."]))])
    stores(tmp_path, REF, [("MainZone-Continued", lines_at(["deer away."]))])
    _rule(tmp_path, "seams.md", "| ref | ruling | by | note |",
          f"| {REF} | continues | ed | mid-word |")
    book = Book(tmp_path)
    first, second = book.page("1-047"), book.page(REF)
    assert _words(first)[-1] == "reindeer" and first["blocks"][0]["runs_on"]
    assert _words(second) == ["away."] and second["turns"][0]["from"] == "1-047"
    assert unaccounted(first, raw_lines("1-047", tmp_path), raw_lines(REF, tmp_path)) == []
    assert unaccounted(second, raw_lines(REF, tmp_path)) == []


ERRATA = "| ref | line | printed | corrected | status | by | note |"


@pytest.mark.parametrize("printed, corrected, reads", [
    ("teh", "the", ["saw", "the", "old", "man."]),
    ("teh old", "theold", ["saw", "theold", "man."]),
    ("old", "o ld", ["saw", "teh", "o", "ld", "man."]),
])
def test_the_text_reads_the_correction_and_keeps_the_print(
        tmp_path, printed, corrected, reads):
    book = _page(tmp_path, ["saw teh old man."])
    line = book.lines(REF)[0]["line_id"]
    _rule(tmp_path, "errata.md", ERRATA,
          f"| {REF} | {line} | {printed} | {corrected} | ratified | ed | |")
    page = Book(tmp_path).page(REF)
    assert _words(page) == reads
    assert [w["sic"] for w in page["blocks"][0]["words"] if "sic" in w] == [printed]
    assert unaccounted(page, raw_lines(REF, tmp_path)) == []


def test_a_native_form_is_never_emended(tmp_path):
    book = _page(tmp_path, ["saw qeˊlᴇ there."])
    line = book.lines(REF)[0]["line_id"]
    _rule(tmp_path, "errata.md", ERRATA,
          f"| {REF} | {line} | qeˊlᴇ | qeˊle | ratified | ed | |")
    page = Book(tmp_path).page(REF)
    assert "qeˊlᴇ" in _words(page) and len(page["refused"]) == 1


def test_the_check_sees_a_lost_a_doubled_and_a_changed_word(tmp_path):
    """Known-bad pages: a check that passes these would pass anything."""
    good = _page(tmp_path, ["saw the old man."]).page(REF)
    lines = raw_lines(REF, tmp_path)
    assert unaccounted(good, lines) == []
    for spoil in (lambda ws: ws.pop(1), lambda ws: ws.insert(1, ws[1]),
                  lambda ws: ws.reverse(), lambda ws: ws[1].update(text="teh")):
        bad = copy.deepcopy(good)
        spoil(bad["blocks"][0]["words"])
        assert unaccounted(bad, lines)


def test_the_commands_show_the_text_and_fail_on_a_correction_not_applied(
        tmp_path, capsys):
    from harness.cli import main
    line = _page(tmp_path, ["saw teh old man."]).lines(REF)[0]["line_id"]
    root = ["--root", str(tmp_path)]
    assert main(["text", "check", REF, *root]) == 0
    _rule(tmp_path, "errata.md", ERRATA,
          f"| {REF} | {line} | teh | the | ratified | ed | |")
    for words in ([], ["--words"]):
        assert main(["text", "show", REF, *words, *root]) == 0
        assert "the" in capsys.readouterr().out
    _rule(tmp_path, "errata.md", ERRATA,
          f"| {REF} | {line} | gone | the | ratified | ed | |")
    assert main(["text", "check", REF, *root]) == 1


@pytest.mark.parametrize("label, whole", [("MainZone-Continued", True),
                                          ("MainZone-P", False)])
def test_an_unsettled_turn_joins_a_hyphen_into_a_block_labelled_continued(
        tmp_path, label, whole):
    """No indent measured, no ruling: the hyphen and the editor's label decide (1-152)."""
    stores(tmp_path, "1-046", [("MainZone-P", lines_at(["one reindeer."]))])
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["They drove rein-"]))])
    stores(tmp_path, REF, [(label, lines_at(["deer away."]))])
    assert (_words(Book(tmp_path).page("1-047"))[-1] == "reindeer") is whole


def test_a_changed_line_rebuilds_the_book(tmp_path):
    from harness.text import book
    _page(tmp_path, ["one two."])
    assert _words(book(tmp_path).page(REF)) == ["one", "two."]
    assert book(tmp_path) is book(tmp_path)
    stores(tmp_path, REF, [("MainZone-P", lines_at(["one two three."]))])
    assert _words(book(tmp_path).page(REF)) == ["one", "two", "three."]


HYPHENS = "| token | ruling | note |"


@pytest.mark.parametrize("row, whole", [
    (None, "Kereˊt-kun"), ("| Kereˊt-kun | close | |", "Kereˊtkun")])
def test_a_native_word_a_page_turn_cuts_is_one_form_on_the_page_it_starts_on(
        tmp_path, row, whole):
    """No half is offered on either page. A ruling on the word holds for it with an
    English ending, and without one the hyphen stands as printed."""
    stores(tmp_path, "1-046", [("MainZone-P", lines_at(["one reindeer."]))])
    stores(tmp_path, "1-047", [("MainZone-P", lines_at([nfd("known as Kereˊt-")]))])
    stores(tmp_path, REF, [("MainZone-Continued", lines_at([nfd("kun’s helper. Taˊaq")]))])
    _rule(tmp_path, "seams.md", "| ref | ruling | by | note |",
          f"| {REF} | continues | ed | mid-word |")
    if row:
        _rule(tmp_path, "hyphens.md", HYPHENS, nfd(row))
    forms = {r: [t["text"] for t in tier1_terms(r, tmp_path, keys=False)]
             for r in ("1-047", REF)}
    assert forms == {"1-047": [nfd(whole)], REF: [nfd("Taˊaq")]}
    assert Book(tmp_path).reached("1-047") == ({nfd("kereˊt-kun")} if row else set())


@pytest.mark.parametrize("first, second, found", [
    ({"Ай"}, {"гынто"}, True), ({"Айгынто"}, set(), True), ({"Ай"}, set(), False)])
def test_a_reader_lists_a_broken_word_whole_or_by_its_halves(first, second, found):
    """1-116: the plain-lettered `Айгынто`, listed as `Ай` and `гынто`."""
    word = {"at": [["l1", 60, "Ай-"], ["l2", 3, "гынто,"]]}
    lists = {None: {"l1": first, "l2": second}}
    assert _is_listed("Айгынто", word, lists, lambda t: t) is found
