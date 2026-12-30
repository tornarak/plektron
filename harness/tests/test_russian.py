"""A `ru` alias row reaches its word in every case: `russian.variants`, through `entities.match`."""

import unicodedata

from harness import entities, russian


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def claim(ident: str, lang: str) -> dict:
    return {"id": ident, "lang": lang, "auto": True, "scope": "", "approved": True,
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


def test_what_is_an_animal_s_keeps_its_soft_sign():
    """«тюленій жиръ», seal fat: `ій`, then `ь` before every ending."""
    got = russian.variants("тюленій")
    assert {nfd(w) for w in ("тюленьяго", "тюленьей", "тюленьи", "Тюленьимъ")} <= {*got}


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


def test_a_printed_word_is_counted_under_its_lemma_whatever_its_ending():
    key = lambda w: russian.lemma(nfd(w))[0]
    assert {key(w) for w in ("бѣжали", "бѣжалъ", "бѣжать")} == {"бежать"}
    assert {key(w) for w in ("Колыма", "Колымы", "Колымѣ")} == {"Колыма"}
    assert russian.lemma(nfd("Колымѣ"))[2]                    # a proper noun
    # An unknown word is cut, not guessed: a native name declined in Russian.
    assert {key(w) for w in ("Пенелькута", "Пенелькутомъ", "Пенелькутъ")} == {nfd("Пенелькут")}
    # Case is kept in the key: the place is not the adjective.
    assert key("Сухарномъ") != key("сухарнаго")


def test_the_pre_reform_spelling_is_looked_up_in_the_modern_one():
    assert russian.modern(nfd("разсказъ")) == "рассказ"
    assert russian.modern(nfd("добраго")) == "доброго"
    assert russian.modern(nfd("бѣлыя")) == "белые"


def test_only_russian_prose_is_looked_up():
    for w in ("Рэ́мкыlын", "Kjellmann", "reindeer", "ђык"):
        assert russian.lemma(nfd(w)) == (nfd(w), False, False)


def test_an_opening_quote_opens_a_sentence():
    from harness.detectors import opens_sentence
    text = nfd("говоритъ: «Напрасно!» и Колыма")
    assert opens_sentence(text, text.index(nfd("Напрасно")))
    assert not opens_sentence(text, text.index(nfd("Колыма")))


def test_a_link_over_an_erratum_is_read_as_printed():
    from lxml import etree

    from harness.validate import _printed
    el = etree.fromstring('<rs xmlns="http://www.tei-c.org/ns/1.0">мысу '
                          '<choice><sic>Вежнева</sic><corr>Дежнева</corr></choice></rs>')
    assert _printed(el) == "мысу Вежнева"


def test_a_case_two_cards_reach_by_declension_is_contested():
    from harness.validate import _matched_disambig
    idx = {nfd("Якутскъ"): [claim("place:yakutsk", "ru")],
           nfd("Якутскій"): [claim("people:yakut", "ru")]}
    hit = _matched_disambig(nfd("Якутскомъ"), idx)
    assert hit is not None and sorted(hit["ids"]) == ["people:yakut", "place:yakutsk"]


def test_a_noun_in_ія_keeps_its_ending_and_an_adjective_loses_it():
    """«Россія» is «Россия», never «россие»: the plural adjective's -ія → -ие is
    taken only where the spelling is not already a word."""
    from harness.russian import lemma, modern
    assert modern("Россія") == "россия" and modern("исторія") == "история"
    assert modern("русскія") == "русские" and modern("новыя") == "новые"
    assert lemma("Россія") == lemma("Россіи") == ("Россия", True, True)
    assert lemma("исто-рія")[0] == "история"
