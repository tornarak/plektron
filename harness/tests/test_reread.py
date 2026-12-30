"""`reread`: where a text and its own recognizer part. The model itself is not run."""
from __future__ import annotations

import json
import unicodedata

import pytest

from harness.reread import differences, habits, kind

KNOWN = frozenset({("п", "н")})


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


@pytest.mark.parametrize("was,read,native,want", [
    ("поле", "ноле", False, "habit"),
    ("Кукуlпын", "Кукуlнын", True, "native"),       # no sense there to say which is meant
    ("поле", "ноли", False, "letter"),              # one habit does not excuse the rest
    ("то́ну", "тону", False, "stress"),
    ("Калъ—великаго", "Калъ-великаго", False, "dash"),
    ("слѣды?", "слѣды?.", False, "stop"),
    ("Сеи", "сеи", False, "case"),
])
def test_what_a_difference_is_in(was, read, native, want):
    assert kind(nfd(was), nfd(read), native, KNOWN) == want


def test_a_stress_on_another_letter_is_one_word_and_not_two_marks():
    rows = differences("къ појаа́чен вѣрно", "къ поја́ачен вѣрно", {nfd("појаа́чен")})
    assert [(r["kind"], r["text"], r["read"]) for r in rows] == [
        ("native", nfd("појаа́чен"), nfd("поја́ачен"))]


def test_words_beside_each_other_are_told_apart_and_a_lost_space_is_seen():
    rows = differences("онъ пошелъ домой", "онъ ношелъ домои", set(), KNOWN)
    assert [r["kind"] for r in rows] == ["habit", "letter"]
    row, = differences("и такъ далѣе", "итакъ далѣе", set())
    assert (row["kind"], row["text"], row["read"]) == ("space", "и такъ", "итакъ")


def test_a_mark_with_a_space_about_it_is_a_dash():
    row, = differences("Да! — Нѣтъ", "Да! Нѣтъ", set())
    assert row["kind"] == "dash" and row["text"] == "—" and row["read"] == ""


def test_habits_are_the_models_own_and_a_model_with_no_manifest_has_none(tmp_path):
    model = tmp_path / "text-rec.safetensors"
    assert habits(model) == frozenset()
    model.with_suffix(".json").write_text(json.dumps({"habits": [["п", "н"]]}),
                                          encoding="utf-8")
    assert habits(model) == KNOWN
