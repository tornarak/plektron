"""The lexicon as a glossary: a word to a row, what it means in short, its other forms after it."""
from __future__ import annotations

import pytest

from harness.rulings import Meaning, There, in_short
from harness.web import edition, stores


def _form(form: str, langs: str = "ckt") -> dict:
    return {"form": form, "key": "", "count": 1, "langs": langs.split(), "note": False,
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
    assert (word["means"], word["within"]) == ("", [("činiˊtu liˊg̣nin", "")])


def test_a_phrase_with_a_card_is_led_to_and_has_no_row(glossary, monkeypatch):
    """One a page does not set has no card: it is said, and no word in it is linked instead."""
    a, b, c = "činiˊtu liˊg̣nin", "čičeˊtu liˊg̣nin", "ran vai"
    monkeypatch.setattr(stores, "phrases", lambda root: {a: ["1-001"], c: ["1-001"]})
    got = _words(glossary([_form(f) for f in ("činiˊtu", "liˊg̣nin", "čičeˊtu", "vai")],
                          _m("činiˊtu", description=f"a word of {a}"),
                          _m("liˊg̣nin", description=f"a word of {a} and {b}"),
                          _m("čičeˊtu", description=f"a word of {b}"),
                          _m("vai", description=f"a word of {c}"),
                          _m(a, gloss="his own"), _m(c))["Chukchi"])
    assert {f: w["within"] for f, w in got.items()} == {
        "činiˊtu": [(a, a)], "liˊg̣nin": [(a, a), (f" and {b}", "")], "čičeˊtu": [(b, "")],
        "vai": [(c, c)]}


def test_words_stand_in_the_order_of_their_plain_letters_and_no_language_is_empty(glossary):
    got = glossary([_form(f) for f in ("ñaˊw", "äˊlo", "-lqäl", "Aˊčon")] + [_form("x", "kpy")])
    assert list(got) == ["Chukchi", "Koryak"]
    assert list(_words(got["Chukchi"])) == ["Aˊčon", "äˊlo", "-lqäl", "ñaˊw"]


def test_a_word_of_several_languages_says_which_and_a_call_of_none_does_not(glossary):
    got = glossary([_form("veˊqän", "ckt kpy"), _form("Hē", "mul"), _form("ran", "")])
    assert list(got) == ["multiple languages", "unassigned"]
    assert {f: w["tongues"] for f, w in _words(got["multiple languages"]).items()} == {
        "veˊqän": ["Chukchi", "Koryak"], "Hē": []}


def test_two_that_differ_in_a_capital_are_one_row_unless_they_mean_different_things(glossary):
    got = glossary([_form(f) for f in ("Ho", "ho", "Taˊn˙ñɪtan", "Taˊn˙ñɪn", "Aiˊwan", "aiˊwan")],
                   _m("Ho", gloss="Go ahead!"), _m("ho", gloss="Go ahead!"),
                   _m("Taˊn˙ñɪn", gloss="foreigner"), _m("taˊn˙ñɪtan", "Taˊn˙ñɪn"),
                   _m("Aiˊwan", gloss="Eskimo"), _m("aiˊwan", gloss="a relative"))
    assert {f: [o["form"] for g in w["others"] for o in g["forms"]]
            for f, w in _words(got["Chukchi"]).items()} == {
        "ho": ["Ho"], "Taˊn˙ñɪn": ["Taˊn˙ñɪtan"], "Aiˊwan": [], "aiˊwan": []}


def test_a_word_several_entries_claim_leads_to_their_disambiguation(tmp_path, monkeypatch):
    from harness import entities
    monkeypatch.setattr(stores, "load", lambda root: {})
    monkeypatch.setattr(stores, "cards", lambda root: {})
    monkeypatch.setattr(edition, "alias_index", lambda store: {})
    monkeypatch.setattr(edition, "disambiguations", lambda index: {})
    monkeypatch.setattr(entities, "match", lambda form, index, made=None: [
        {"start": 0, "end": len(form), "ids": ["people:a", "people:b"], "disambig": "disambig:x"}])
    got, = edition._named(tmp_path, "Aiˊwan", "/b")
    assert (got["id"], got["cls"], got["url"]) == (
        "disambig:x", "disambiguation", "/b/entity/disambig/x")


def test_the_list_has_what_the_pages_set_as_native(tmp_path, monkeypatch):
    """A suffix with its hyphen, a word no glyph gives away, no misprint a page corrects, and
    the languages a line's ruling says."""
    monkeypatch.setattr(edition, "_attested_forms", lambda native: [
        {"form": "lqäl", "key": "lqa:l", "count": 1}, {"form": "taˊn", "key": "ta'n", "count": 2}])
    for name, value in {"native": {}, "dictionary": {}, "not_native": frozenset(),
                        "languages": {"taˊn": "ckt kpy"}, "misprints": frozenset({"tan"}),
                        "attestations": {"-lqäl": [("1-001", "ckt")], "inuk": [("1-002", "ipk")],
                                         "tan": [("1-001", "ckt")],
                                         "taˊn": [("1-001", "ckt"), ("1-002", "mul")]}}.items():
        monkeypatch.setattr(stores, name, lambda root, v=value: v)
    norm = edition.lookup.norm_form
    monkeypatch.setattr(edition.lookup, "norm_form", lambda f: f)
    assert {f["form"]: f["langs"] for f in edition._forms(tmp_path)} == {
        "-lqäl": ["ckt"], "inuk": ["ipk"], "taˊn": ["ckt", "kpy"]}
    assert norm("taˊn")


def test_a_long_branch_is_divided_by_letter(glossary):
    got = glossary([_form(f"{a}{n}") for a in "ab" for n in map(chr, range(97, 97 + 26))]
                   + [_form(f"ђ{n}") for n in map(chr, range(97, 97 + 12))])
    assert [p["letter"] for p in got["Chukchi"]["letters"]] == ["A", "B", "G"]


@pytest.mark.parametrize("row,said", [
    (_m("x", gloss="передняя стѣна", description='"the front wall", raised to go in'), "“the front wall”"),
    (_m("x", gloss="ругательство", description="a curse; coarse"), "a curse"),
    (_m("x", gloss="Разсѣшна"), "“Разсѣшна”"),
    (_m("x", gloss="owner", description="of a herd"), "“owner”"),
    (_m("x", description="interjection: a dog-driving call; said twice"),
     "interjection: a dog-driving call"),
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


def test_entries_are_listed_by_title_and_people_by_surname():
    from harness.entities import children, title_order
    def rec(ident, title, within=""):
        return {"id": ident, "class": ident.split(":")[0], "canonical": title, "within": within,
                "part_of": ""}
    rows = [rec("sky:a", "Wagoner"), rec("sky:z", "Čeiˊtun"), rec("person:boas", "Franz Boas"),
            rec("person:adler", "Bruno Adler")]
    assert [r["id"] for r in sorted(rows, key=title_order)] == [
        "person:adler", "person:boas", "sky:z", "sky:a"]
    kids = [rec("land:p", "P"), rec("river:a", "Zeta", "land:p"), rec("water:z", "Alpha", "land:p")]
    assert children({r["id"]: r for r in kids})["land:p"] == ["water:z", "river:a"]
