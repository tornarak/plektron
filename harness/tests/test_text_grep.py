"""The search over the one text (`harness/search.py`, `text grep`)."""
from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path

import pytest
from click.testing import CliRunner
from conftest import write_captions, write_project

from harness import search
from harness.cli import build_parser, main
from harness.layout import stem, texts
from harness.tests.test_figure_pairing import _fig_alto
from harness.tests.test_generate import lines_at, ruled, stores
from harness.text import book

REPO = Path(__file__).resolve().parents[2]
REF = "1-048"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def page(root: Path, *lines: str, ref: str = REF, label: str = "MainZone-P") -> Path:
    stores(root, ref, [(label, lines_at([nfd(t) for t in lines]))])
    return root


def find(root, pattern, **kw):
    return search.grep([root], pattern, **kw)["matches"]


def where(rows):
    return [(r["page"], r["line"]) for r in rows]


def test_a_word_and_a_phrase_are_found_across_a_line_end(tmp_path):
    page(tmp_path, "reindeer walk. They drove the rein-", "deer over the", "ice.")
    assert len(find(tmp_path, "reindeer")) == 2
    row, = find(tmp_path, "reindeer over the ice")
    assert (row["page"], row["line"], row["rank"]) == (REF, 0, "gt")
    assert "drove the reindeer over the ice." in row["text"]


def test_a_phrase_is_found_across_a_page_turn_and_stands_where_it_starts(tmp_path):
    page(tmp_path, "They drove the old", ref="1-047")
    page(tmp_path, "reindeer away.", label="MainZone-Continued")
    ruled(tmp_path, "page_join", f"{REF} | continues | ", by="ed", note="mid-sentence")
    assert where(find(tmp_path, "old reindeer")) == [("1-047", 0)]
    assert where(find(tmp_path, "away")) == [(REF, 0)]
    assert where(find(tmp_path, "old reindeer|away", refs=[REF])) == [(REF, 0)]


def stands(root, *forms, but=("", -1)):
    return [[(h["page"], h["line"], h["parts"][1]) for h in f["hits"]]
            for f in search.standing(search.passages(root), list(forms), but)]


def test_two_spellings_are_shown_where_each_stands_off_the_line_in_question(tmp_path):
    page(tmp_path, "The Raven Kuˊrkɪl spoke.", "Kuˊrkɪl, the", "Kuˊurkɪl-people and Kuˊrkɪlɪn.")
    a, b = stands(tmp_path, "Kuˊrkɪl", "Kuˊurkɪl", but=(REF, 0))
    assert a == [(REF, 1, nfd("Kuˊrkɪl"))], "not its own line, and not a longer word"
    assert b == [(REF, 2, nfd("Kuˊurkɪl"))]
    # A mark is part of its letter, and a form's own punctuation is not part of the word.
    assert stands(tmp_path, "Kuˊrkɪl,", "Kuˊrk")[1] == []
    assert len(stands(tmp_path, "Kuˊrkɪl,")[0]) == 2


def test_case_counts_only_where_it_is_the_question(tmp_path):
    page(tmp_path, "Eˊñeñ is", "an eˊñeñ of", "The camp")
    assert [len(x) for x in stands(tmp_path, "Eˊñeñ", "eˊñeñ")] == [1, 1]
    assert [len(x) for x in stands(tmp_path, "the", "teh")] == [1, 0]


def test_a_place_already_ruled_a_misprint_is_evidence_for_both(tmp_path):
    page(tmp_path, "He saw teh old man.")
    line = book(tmp_path).lines(REF)[0]["line_id"]
    ruled(tmp_path, "misprint", f"{line} | teh | the", by="ed")
    a, b = search.standing(search.passages(tmp_path), ["teh", "the"], ("", -1))
    assert [(h["meant"], h["parts"]) for h in a["hits"]] == [
        ("the", ["He saw ", "the", " old man."])]
    assert [h["printed"] for h in b["hits"]] == ["teh"]


def test_a_misprint_is_found_as_corrected_and_the_print_is_said(tmp_path):
    page(tmp_path, "He saw teh old man.")
    line = book(tmp_path).lines(REF)[0]["line_id"]
    ruled(tmp_path, "misprint", f"{line} | teh | the", by="ed")
    row, = find(tmp_path, "the old")
    assert row["printed"] == "teh"
    row, = find(tmp_path, "man")
    assert row["printed"] == ""
    assert find(tmp_path, "teh") == []
    row, = find(tmp_path, "teh", printed=True)
    assert row["text"] == "He saw teh old man."


def test_the_print_has_the_lines_as_they_stand(tmp_path):
    page(tmp_path, "They drove the rein-", "deer away.")
    assert where(find(tmp_path, "^deer", printed=True)) == [(REF, 1)]
    assert find(tmp_path, "^deer") == []


def test_a_caption_is_searched_on_a_plate_too(tmp_path):
    page(tmp_path, "Nothing here.")
    _fig_alto(tmp_path, "1-049", [("mz_1-049_002", "GraphicZone-FigDesc", 100, 620, 500, 40)])
    write_captions(tmp_path, {"1-049|002": "A Gondatti\nsled."})
    assert where(find(tmp_path, "gondatti sled")) == [("1-049", "fig:002")]
    assert where(find(tmp_path, "gondatti", printed=True)) == [("1-049", "fig:002")]


def test_a_page_nobody_read_is_searched_as_the_machine_has_it(tmp_path):
    page(tmp_path, "The old man.")
    page(tmp_path, "The old rnan.", ref="1-050")
    (tmp_path / "mz/ocr").mkdir(parents=True, exist_ok=True)
    os.rename(tmp_path / "gt/ocr/chukchi-1-050.xml", tmp_path / "mz/ocr/chukchi-1-050.xml")
    got = search.grep([tmp_path], "old")
    assert [(r["page"], r["rank"]) for r in got["matches"]] == [(REF, "gt"), ("1-050", "mz")]
    assert (got["scope"][0]["pages"], got["scope"][0]["machine_read"]) == (2, 1)


# ------------------------------------------------------------------- the pattern

def test_a_native_form_is_found_by_its_key_in_a_pattern(tmp_path):
    page(tmp_path, "Then the keˊlet came.", "Every keˊletqa went.")
    assert where(find(tmp_path, r"the {ke'let} \w{2,4}")) == [(REF, 0)]
    assert len(find(tmp_path, "{ke'let}")) == 2
    assert where(find(tmp_path, nfd("keˊlet") + r"\b")) == [(REF, 0)]


def test_a_key_does_not_stop_short_of_a_mark(tmp_path):
    page(tmp_path, "the ñaˊun and the ñaˊuñ")
    assert len(find(tmp_path, "{n~a'un}")) == 1


def test_a_composed_letter_finds_the_text(tmp_path):
    page(tmp_path, "near Kuluˊči Bay")
    assert len(find(tmp_path, unicodedata.normalize("NFC", "kuluˊči"))) == 1
    assert find(tmp_path, "kuluˊči", exact=True) == []


def test_a_marked_letter_in_brackets_is_one_letter(tmp_path):
    page(tmp_path, "čet, ket, cet")
    assert len(find(tmp_path, r"\b[čk]et")) == 2


def test_a_key_one_book_lacks_is_said_and_one_no_book_has_is_refused(tmp_path):
    a, b = (page(write_project(tmp_path / n), line)
            for n, line in (("a", "the keˊlet"), ("b", "the bear")))
    got = search.grep([a, b], "{ke'let}")
    assert len(got["matches"]) == 1
    assert [s["no_such_word"] for s in got["scope"]] == ["", "{ke'let}"]
    with pytest.raises(ValueError, match="names no word"):
        search.grep([a, b], "{zo'rb}")


@pytest.mark.parametrize("pattern, says", [
    ("[", "not a regular expression"),
    ("[^č]et", "inside"),
    ("[a-č]et", "inside"),
])
def test_a_pattern_that_would_lie_is_refused(tmp_path, pattern, says):
    page(tmp_path, "the ket")
    with pytest.raises(ValueError, match=says):
        search.grep([tmp_path], pattern)


def test_plain_letters_that_find_nothing_say_how_the_book_spells_it(tmp_path):
    page(tmp_path, "Then the keˊlet came.")
    got = search.grep([tmp_path], "kelet")
    assert got["matches"] == []
    assert [(r["key"], r["form"]) for r in got["spelled"]] == [("{ke'let}", nfd("keˊlet"))]
    assert search.grep([tmp_path], "came")["spelled"] == []


def test_a_long_match_is_cut_in_the_middle(tmp_path):
    page(tmp_path, *["one two three four five six seven eight nine ten"] * 12)
    row, = find(tmp_path, "one.*ten")
    assert len(row["text"]) < 400 and " … " in row["text"]


# --------------------------------------------------------------------- what is kept

def test_the_text_is_kept_and_gathered_again_when_a_page_changes(tmp_path, monkeypatch):
    page(tmp_path, "the old man")
    assert len(find(tmp_path, "old")) == 1
    with monkeypatch.context() as m:
        m.setattr(search, "_gathered", lambda r: pytest.fail("gathered again"))
        assert len(find(tmp_path, "old")) == 1
    page(tmp_path, "the young woman there")
    assert find(tmp_path, "old") == [] and len(find(tmp_path, "young")) == 1


# --------------------------------------------------------------------- the command

def run(*argv):
    r = CliRunner().invoke(build_parser(), ["text", "grep", *argv, "--json"])
    assert r.exit_code == 0, r.output
    return json.loads(r.output)


def test_it_searches_every_book_from_the_repos_root(monkeypatch):
    monkeypatch.chdir(REPO)
    books = {stem(t) for t in texts(REPO)}
    assert {"chukchi", "chukchi-materials"} <= books
    assert {s["book"] for s in run("zzzznotthere")["scope"]} == books
    one = run("zzzznotthere", "--root", "jesup/bogoras-chukchee")
    assert [s["book"] for s in one["scope"]] == ["chukchi"]


def test_named_pages_are_the_only_ones_searched(monkeypatch):
    monkeypatch.chdir(REPO)
    got = run("the", "1-042", "--root", "jesup/bogoras-chukchee")
    assert {r["page"] for r in got["matches"]} == {"1-042"}
    assert got["scope"][0]["pages"] == 1


def test_a_page_no_book_has_is_a_usage_error(monkeypatch, capsys):
    monkeypatch.chdir(REPO)
    assert main(["text", "grep", "the", "9-999"]) == 2
    assert "9-999" in capsys.readouterr().err


def test_the_old_name_says_where_to_look(capsys):
    assert main(["ocr", "grep", "x", "--all"]) == 2
    assert "text grep" in capsys.readouterr().err
