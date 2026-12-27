"""`rulings/as_printed`: a spelling ruled deliberate, on its line or in the whole book, is
questioned by no check; and by nothing else is it touched."""
from __future__ import annotations

import json
import unicodedata

import pytest

from harness import rulings
from harness.detectors import detect_all, native_corpus, suggest_lexicon
from harness.marks import gt_conflicts, page_issues
from harness.tests.test_generate import ruled
from harness.tests.test_proposal_marks import _config, _gt, _proposal


def nfd(s):
    return unicodedata.normalize("NFD", s)


def meant(root, *rows, status="", by="model:a"):
    ruled(root, "as_printed", *rows, note="how it is known", status=status, by=by)


def misses(root, *lines):
    return {f["token"] for f in detect_all([nfd(x) for x in lines], root)["tokens"]}


def test_a_row_for_the_whole_book_silences_the_unknown_word(tmp_path):
    assert "Zorblat" in misses(tmp_path, "the Zorblat said")
    meant(tmp_path, " | zorblat")
    assert not misses(tmp_path, "the Zorblat said", "ZORBLAT. The zorblat-eaters")
    assert "Zorblats" in misses(tmp_path, "the Zorblats said")


@pytest.mark.parametrize("status", ["mz", "model:a"])
def test_a_row_only_its_writer_has_read_silences_nothing(tmp_path, status):
    """A reader who misread a letter would else switch off the check that catches it."""
    meant(tmp_path, " | zorblat", status=status)
    assert rulings.as_printed(tmp_path) == {}
    assert "zorblat" in misses(tmp_path, "the zorblat said")


def test_a_row_for_the_whole_book_answers_every_place(tmp_path):
    _config(tmp_path)
    for ref in ("2-030", "3-119"):
        _gt(tmp_path, ref, ["neˊlyiᵋ", "neˊlyɪᵋ"])
    meant(tmp_path, " | neˊlyiᵋ")
    rows = gt_conflicts(tmp_path)["conflict"]
    assert {r["ref"] for r in rows if r["exempt"]} == {"2-030", "3-119"}
    assert {nfd(r["form"]) for r in rows if r["exempt"]} == {nfd("neˊlyiᵋ")}


def test_a_reading_that_keeps_a_ruled_form_is_not_asked_again(tmp_path):
    _config(tmp_path)
    _gt(tmp_path, "2-030", ["neˊlyɪᵋ"])
    p = _proposal(tmp_path, "1-001", ["neˊlyiᵋ"])
    p = p or tmp_path / "review/1-001/proposal.json"
    assert page_issues(p, "1-001", tmp_path)
    meant(tmp_path, " | neˊlyiᵋ")
    assert not page_issues(p, "1-001", tmp_path)


def test_a_ruled_form_is_still_a_native_one(tmp_path):
    _config(tmp_path)
    _gt(tmp_path, "2-030", ["neˊlyiᵋ here"])
    before = native_corpus(tmp_path)
    meant(tmp_path, " | neˊlyiᵋ")
    assert native_corpus(tmp_path) == before != []


def test_the_lookalike_list_leaves_it_out(tmp_path):
    from harness.normalize import scan
    _config(tmp_path)
    _gt(tmp_path, "2-030", ["called kin·un there"])

    def asked():
        return [h for h in scan(tmp_path)["lookalikes"] if "kin" in h["token"]]
    assert asked()
    meant(tmp_path, "mz_2-030_l0 | kin·un")
    assert not asked()
    meant(tmp_path, "mz_2-031_l0 | kin·un")
    assert asked(), "a row is about its own page"
    meant(tmp_path, " | kin·un")
    assert not asked()


def test_it_closes_no_hyphen(tmp_path):
    """It silences questions and nothing else: what a line end broke is `hyphen`'s."""
    from harness.text import book
    _config(tmp_path)
    _gt(tmp_path, "2-030", ["here"])
    meant(tmp_path, " | zorblat")
    assert "zorblat" not in book(tmp_path).words


def test_only_a_row_here_may_leave_its_line_blank():
    row = {"line": "", "form": "x", "by": "ed", "review": "ed", "note": "known"}
    rulings.check_row("t", "as_printed", dict(row))
    with pytest.raises(rulings.Malformed, match="does not say its page"):
        rulings.check_row("t", "language_here", {**row, "lang": "ckt"})


def test_the_miss_list_names_no_ruled_word(tmp_path):
    _config(tmp_path)
    _gt(tmp_path, "2-030", ["the zorblat and the quimble"])
    meant(tmp_path, " | zorblat")
    got = suggest_lexicon(tmp_path)
    assert "quimble" in json.dumps(got) and "zorblat" not in json.dumps(got)
