"""The lexicon as a glossary: a word to a row, what it means in short, its other forms after it."""
from __future__ import annotations

import pytest

from harness.rulings import Meaning, There, in_short
from harness.web import edition, stores


def _form(form: str, lang: str = "ckt") -> dict:
    return {"form": form, "key": "", "count": 1, "lang": lang, "langs": [lang], "note": False,
            "proposed": False}


def _m(form: str, word: str = "", gloss: str = "", description: str = "", tags: str = "",
       there=None) -> Meaning:
    return Meaning(form, word, gloss, description, tags, there)


@pytest.fixture
def glossary(tmp_path, monkeypatch):
    def made(forms: list[dict], *rows: Meaning, store: dict | None = None) -> dict[str, dict]:
        monkeypatch.setattr(stores, "dictionary", lambda root: {r.form: r for r in rows})
        monkeypatch.setattr(stores, "load", lambda root: store or {})
        return {g["name"]: g for g in edition._glossary(tmp_path, forms)}
    return made


def _words(group: dict) -> dict[str, dict]:
    return {w["form"]: w for part in group["letters"] for w in part["words"]}


def test_a_words_spellings_and_plural_follow_it_and_have_no_row(glossary):
    got = glossary([_form(f) for f in ("keˊlet", "Keˊlᴇ", "keˊlᴇ")],
                   _m("keˊlᴇ", gloss="spirit"), _m("Keˊlᴇ", "keˊlᴇ"),
                   _m("keˊlet", "keˊlᴇ", tags="plural"))
    word, = _words(got["Chukchi"]).values()
    assert (word["form"], word["means"], got["Chukchi"]["count"]) == ("keˊlᴇ", "“spirit”", 1)
    assert [(o["tags"], [f["form"] for f in o["forms"]]) for o in word["others"]] == [
        ("", ["Keˊlᴇ"]), ("plural", ["keˊlet"])]


def test_a_spelling_of_a_word_no_page_has_is_a_word(glossary):
    got = glossary([_form("Iluˊkälin")], _m("Iluˊkälin", "Iluˊkälin eˊñer"))
    assert list(_words(got["Chukchi"])) == ["Iluˊkälin"]


def test_a_part_of_a_phrase_says_which(glossary):
    word, = _words(glossary([_form("činiˊtu")], _m(
        "činiˊtu", description="a word of činiˊtu liˊg̣nin"))["Chukchi"]).values()
    assert (word["means"], word["within"]) == ("", "činiˊtu liˊg̣nin")


def test_words_stand_in_the_order_of_their_plain_letters_and_no_language_is_empty(glossary):
    got = glossary([_form(f) for f in ("ñaˊw", "äˊlo", "-lqäl", "Aˊčon")] + [_form("x", "kpy")])
    assert list(got) == ["Chukchi", "Koryak"]
    assert list(_words(got["Chukchi"])) == ["Aˊčon", "äˊlo", "-lqäl", "ñaˊw"]


def test_a_long_branch_is_divided_by_letter(glossary):
    got = glossary([_form(f"{a}{n}") for a in "ab" for n in map(chr, range(97, 97 + 26))]
                   + [_form(f"ђ{n}") for n in map(chr, range(97, 97 + 12))])
    assert [p["letter"] for p in got["Chukchi"]["letters"]] == ["A", "B", "G"]


@pytest.mark.parametrize("row,said", [
    (_m("x", gloss="передняя стѣна", description='"the front wall", raised to go in'), "“the front wall”"),
    (_m("x", gloss="ругательство", description="a curse; coarse"), "a curse"),
    (_m("x", gloss="Разсѣшна"), "“Разсѣшна”"),
    (_m("x", gloss="owner", description="of a herd"), "“owner”"),
    (_m("x", description="a reply (“no; not I”); said by women"), "a reply (“no; not I”)"),
    (_m("x", there=There("chukchi", "The Chukchee", "y", "“buck”")), "“buck”")])
def test_a_meaning_in_short_is_english_and_whole(row, said):
    assert in_short(row) == said


def test_the_page_is_a_glossary_with_the_filter(tmp_path, monkeypatch):
    from harness.tests.test_edition_runs import _app
    monkeypatch.setattr(edition, "_forms", lambda root: [_form("Aˊčon")])
    page = _app(tmp_path).get("/edition/lexicon").text
    assert "id='tree-filter'" in page and "1 words · 1 forms" in page
    assert "A'c^on" not in page and "1×" not in page
