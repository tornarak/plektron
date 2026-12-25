"""A `ru` alias row reaches its word in every case: `russian.variants`, through `entities.match`."""

import unicodedata

from harness import entities, russian


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def claim(ident: str, lang: str) -> dict:
    return {"id": ident, "lang": lang, "auto": True, "scope": "", "status": "ratified",
            "word": ""}


def test_a_base_form_reaches_its_declension_in_every_case():
    got = set(russian.variants("Колыма"))
    for want in ("Колыма", "Колымы", "Колымѣ", "Колымой", "колымы", "КОЛЫМѢ"):
        assert nfd(want) in got
    assert russian.variants("Колыма")[0] == nfd("Колыма")


def test_an_adjective_and_a_compound_decline_where_russian_declines_them():
    adj = set(russian.variants("Чукотскій"))
    assert {nfd("чукотскаго"), nfd("Чукотскихъ"), nfd("чукотскія")} <= adj
    compound = set(russian.variants("Нижне-Колымскъ"))
    assert nfd("Нижне-Колымскѣ") in compound
    phrase = set(russian.variants("Анюйская крѣпость"))
    assert nfd("Анюйской крѣпости") in phrase


def test_the_forms_a_first_draft_of_the_table_missed():
    # A noun in -ія is a noun, not an adjective's plural.
    assert {nfd("Академіи"), nfd("Академію")} <= set(russian.variants("Академія"))
    # The adjective's locative, the genitive plural in -ей.
    assert nfd("чукотскомъ") in set(russian.variants("чукотскій"))
    assert nfd("чукчей") in set(russian.variants("чукча"))
    # A phrase whose first word a sentence sets in lower case keeps the rest's case.
    assert nfd("мыса Дежнева") in set(russian.variants("Мысъ Дежневъ"))


def test_what_the_endings_cannot_explain_is_not_reached():
    # The fleeting vowel is a row of its own, never a guess.
    assert nfd("чукочъ") not in set(russian.variants("Чукча"))
    # A stem under three letters is not inflected at all.
    assert russian.variants("Уа") == tuple(dict.fromkeys(
        nfd(s) for s in ("Уа", "уа", "Уа", "УА")))


def test_only_a_russian_row_declines():
    idx = {nfd("Колыма"): [claim("river:kolyma", "ru")],
           "Omolon": [claim("river:omolon", "")]}
    hits = entities.match(nfd("вверхъ по Колымѣ, а не по колымой; Omolona"), idx)
    assert [(h["text"], h["ids"]) for h in hits] == [
        (nfd("Колымѣ"), ["river:kolyma"]), (nfd("колымой"), ["river:kolyma"])]


def test_a_capital_is_reported_as_the_row_it_is_the_capital_of():
    # «Таньги» is «таньги» raised and «таньга» declined: one spelling to `once`,
    # so the row reported must be the same word as the lower-case occurrence.
    idx = {nfd("таньга"): [claim("people:t", "ru")], nfd("таньги"): [claim("people:t", "ru")]}
    hits = entities.match(nfd("Таньги пришли, и таньги ушли"), idx)
    assert [h["form"] for h in hits] == [nfd("таньги"), nfd("таньги")]


def test_a_row_another_card_calls_native_climbs_the_ladder_alone():
    form = nfd("Парень")
    idx = {form: [claim("place:paren", "ru"), claim("person:x", "ckt")]}
    assert not entities.is_russian(idx[form])
    assert entities.match(nfd("парень и Пареня"), idx) == []
    assert [h["text"] for h in entities.match(form, idx)] == [form]
