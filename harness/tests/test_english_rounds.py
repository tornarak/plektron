"""A round of agents on the English: whole tales out, answers in, a coordinator's reading."""
from __future__ import annotations

import json

import pytest

from harness import english as E
from harness import english_rounds as R
from harness import english_words, translation
from harness.names import keyed
from harness.tests.test_english import (  # noqa: F401
    BY,
    FORM,
    REF,
    done,
    key,
    srcs,
    stored,
    who,
    workspace,
)
from harness.tests.test_lexicon_tokens import nfd

ED, CO = "model:editor", "model:coordinator"
TOC = {"entries": [
    {"id": "ch", "level": 1, "chapter": "I", "title": "Тексты", "title_en": ""},
    {"id": "n1", "level": 2, "number": "1", "title": "Сказка", "title_en": "A tale"},
    {"id": "n2", "level": 2, "number": "2", "title": "Другая", "title_en": ""}]}

SECOND = nfd("""<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text xml:lang="ru"><body>
  <pb n="6"/><p>Конецъ сказки<ref type="note" n="1" resp="#mz">¹</ref>.</p>
  <milestone unit="section" n="n2" type="number" resp="#mz"/>
  <p>Въ пологу сидитъ<ref type="note" n="2" resp="#mz">²</ref>.</p>
  <note n="1" place="bottom">Первое.</note><note n="2" place="bottom">Второе.</note>
  </body></text></TEI>""")


@pytest.fixture
def book(workspace):  # noqa: F811
    """Two tales, the second starting halfway down the second page."""
    page = workspace / "tei" / "chukchi-1-061.xml"
    page.write_text(page.read_text().replace(
        '<pb n="5"/>', '<pb n="5"/><milestone unit="section" n="n1" resp="#mz"/>'))
    (workspace / "tei" / "chukchi-1-062.xml").write_text(SECOND, encoding="utf-8")
    d = workspace / "edition"
    d.mkdir(exist_ok=True)
    (d / "toc.json").write_text(json.dumps(TOC, ensure_ascii=False, indent=1) + "\n")
    (d / "runs.json").write_text('{"chapter_level": 2}')
    return workspace


def cut(book, agent="translator", id_="r1", by=BY):
    return R.cut(book, id_, R.pages(book), agent, by)


def test_a_block_is_the_tales_it_stands_in_and_a_footnote_its_numbers(book):
    got = {t.id: [E.handle(r, n) for r, n, _ in t.blocks] for t in R.tales(book)}
    assert got == {"n1": ["1-061.1", "1-061.2", "1-061.3", "1-062.1", "1-062.3"],
                   "n2": ["1-062.2", "1-062.4"]}


def test_short_tales_share_a_batch_and_a_long_one_is_split_at_a_printed_part(book, monkeypatch):
    b, = cut(book)["batches"]
    assert [t["tale"] for t in b["tales"]] == ["n1", "n2"]
    # The chapter's title goes with the first tale in it.
    assert b["asks"][5:] == ["title ch", "1-062.2", "1-062.4", "title n2"]
    monkeypatch.setattr(R, "SHARED", 1)
    monkeypatch.setattr(R, "LONG", max(cut(book)["batches"][0]["letters"] // 2 + 1, 1))
    assert len(cut(book)["batches"]) == 2            # no part is numbered: a tale stays whole
    p = book / "tei" / "chukchi-1-061.xml"
    p.write_text(p.read_text().replace(
        '<note type="commentary"', '<p><label type="heading">II.</label></p>'
                                   '<note type="commentary"'))
    assert [len(b["asks"]) for b in cut(book)["batches"]] == [2, 5, 3]      # the `II.` itself


def test_one_block_to_do_comes_with_the_few_about_it(book, monkeypatch):
    R.queue(book, cut(book))
    R.put(book, "r1", "translator-01", answer(book, **{"1-061.1": None}), commit=True)
    monkeypatch.setattr(R, "AROUND", 1)
    b, = cut(book, id_="r2")["batches"]
    assert b["asks"] == ["1-061.1"]
    assert b["tales"][0]["blocks"] == ["1-061.1", "1-061.2"]


def answer(book, **over) -> str:
    said = {"1-061.1": "What a\nwonder¹!\n\nWhat a wonder.", "1-061.2": f"{key(book)} — force.",
            "1-061.3": "News.", "1-062.1": "The tale's end¹.", "1-062.3": "First.",
            "1-062.2": "He sits in the sleeping-room².\n@doubt who sits", "1-062.4": "Second.",
            "title ch": "Texts", "title n2": "Another"} | over
    return "\n\n".join(f"## {h}\n{t}" for h, t in said.items() if t)


@pytest.fixture
def out(book):
    R.queue(book, cut(book))
    return R.claim(book, "r1", book)["batch"]


def test_a_round_from_the_claim_to_its_last_block(book, out):
    assert R.claim(book, "r1", book) is None
    given = (book / R.given("r1", out)).read_text()
    assert "## 1-061.1 p" in given and "@native" in given and FORM not in given
    assert keyed(FORM, book) in given and "## title n2\nДругая" in given
    # A block refused holds up no other, and the same file set right is put again.
    text = answer(book, **{"1-061.2": "Force.", "1-062.4": None})
    got = R.put(book, "r1", out, text, commit=True)
    assert {r["at"] for r in got["refused"]} == {"1-061.2"} and got["silent"] == ["1-062.4"]
    row, = R.reconcile(book, "r1")
    assert row["state"] == "back" and row["left"] == "1-061.2 1-062.4"
    got = R.put(book, "r1", out, answer(book), commit=True)
    assert got["refused"] == [] and got["silent"] == []
    assert R.reconcile(book, "r1")[0]["open"] == 0
    a = srcs(book)[0]
    assert stored(book)[a]["en"] == "What a wonder¹!\n\nWhat a wonder." and who(book, a) == (
        BY, "", "mz")
    toc = json.loads((book / "edition" / "toc.json").read_text())["entries"]
    assert [e["title_en"] for e in toc] == ["Texts", "A tale", "Another"]
    left = {k: len(v) for k, v in R.left(book, R.pages(book)).items() if v}
    assert left == {"doubt": 1, "unedited": 7}


def test_a_tale_out_with_one_round_is_left_to_it(book, out):
    assert cut(book, id_="r2")["batches"] == [] and cut(book, id_="r2")["elsewhere"] == 2
    assert R.release(book, "r1") == [out]
    assert R.claim(book, "r1", book)["batch"] == out


@pytest.fixture
def edited(book, out):
    assert cut(book, "english-editor", "e")["untranslated"] == ["n1", "n2"]
    R.put(book, "r1", out, answer(book), commit=True)
    R.queue(book, cut(book, "english-editor", "e", ED))
    return R.claim(book, "e", book)


def test_the_english_editor_gets_the_english_and_the_source_apart(book, edited):
    given = (book / edited["read"]).read_text()
    assert "What a wonder¹!" in given and nfd("диво") not in given
    assert "@doubt who sits" in given
    assert nfd("диво") in (book / edited["source"]).read_text()


def test_the_editor_is_told_a_native_word_that_has_no_mark(book):
    """`ваlкоl` bears nothing of the notation, and was taken for a slip (1-310)."""
    p = book / "tei" / "chukchi-1-062.xml"
    p.write_text(p.read_text().replace(nfd("Въ пологу"), nfd("Въ ваlкоl")), encoding="utf-8")
    d = book / "review" / "1-062"
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.json").write_text(json.dumps({"lines": {"1": {"native": "ваlкоl"}}}))
    u = translation.units(book, "1-062")[1]
    E.put(book, "1-062", [E.Change(u["src"], en="In the ваlкоl² he sits.")], BY, "translate",
          commit=True)
    b = cut(book)["batches"][0] | {"agent": "english-editor", "asks": ["1-062.2"]}
    assert "@native ваlкоl\n" in R._rendered(book, b)[0]


def test_the_coordinator_reads_the_old_wording_beside_the_new(book, edited):
    b = edited["batch"]
    text = ("## 1-061.1\nOh wonder¹!\n\n## 1-062.2\nHe is sitting in the sleeping-room².\n"
            "@settled\n\n## 1-061.2 1-061.3\n@same\n")
    got = R.put(book, "e", b, text, commit=True)
    assert got["refused"] == [] and got["silent"] == ["1-062.1", "1-062.3", "1-062.4"]
    assert R.to_read(book, "e", ED, book) is None         # nobody reads their own
    got = R.to_read(book, "e", CO, book)
    assert (got["blocks"], got["changed"]) == (4, 2)
    read = (book / got["read"]).read_text()
    assert "@was\nWhat a wonder¹!" in read and "@now\nOh wonder¹!" in read
    got = R.read_over(book, "e", b, "## 1-061.1\n@was\n## the rest\n@right\n", CO, commit=True)
    assert got["refused"] == [] and len(got["filed"]) == 4
    a, form, _ = srcs(book)
    assert stored(book)[a]["en"].startswith("What a wonder¹!") and who(book, a)[2] == CO
    assert who(book, form) == (BY, ED, CO)
    assert R.to_read(book, "e", CO, book) is None


@pytest.mark.parametrize("text, why", [
    ("Hello\n## 1-061.1\nx", "before its first"),
    ("## 1-061.1\n@same\nWonder¹!", "which?"),
    ("## 1-061.1\n@sane", "one of"),
    ("## 1-061.1\n@mark X the Y", "one of"),
    ("## 1-061.1\n@same\n## 1-061.1\n@same", "twice"),
    ("## 1-061.1 1-061.2\nOne English", "several blocks")])
def test_a_file_that_cannot_be_read_files_nothing(text, why):
    assert why in " ".join(R.parse(text)[1])


def test_a_word_of_the_prose_is_known_in_any_ending(book):
    from harness.tests.test_rulings import ruled
    ruled(book, "dictionary", f"{nfd('пологъ')} | | | the sleeping-room", by="ed")
    row = {"word": nfd("пологъ"), "as": "the sleeping-room"}
    assert english_words.of_text(book, [nfd("Въ пологу сидитъ.")]) == [row]
    assert "«" + nfd("пологъ") + "»: the sleeping-room" in "".join(
        R._rendered(book, cut(book)["batches"][0]))
    assert english_words.say(book, nfd("полога"), "the tent", BY)["state"] == "there already"
    known = {"таньга": {"word": "таньга", "as": "x"}}
    assert all(english_words.find(book, known, w) for w in ("таньга", "таньги", "таньгамъ"))
    # A cry of one vowel is not every word that is nothing but an ending.
    cry = {"ы": {"word": "ы", "as": "x"}}
    assert [w for w in ("ы", "и", "я", "меня") if english_words.find(book, cry, w)] == ["ы"]
    with pytest.raises(ValueError, match="native"):
        english_words.say(book, FORM, "force", BY)
    assert translation.check(book, REF)["errors"] == []


def test_an_introduction_is_cut_between_paragraphs(monkeypatch):
    monkeypatch.setattr(R, "LONG", 20)
    says = lambda text, kind="p": ("1-021", 1, {"text": text, "kind": kind})
    blocks = [says("Один абзацъ."), says("и дальше онъ."), says("Второй абзацъ его."),
              says("Примѣчаніе.", "footnote"), says("Третій.")]
    assert [len(x) for x in R._split(R.Tale("i", "", "", blocks))] == [2, 2, 1]


def test_a_name_in_a_russian_case_is_given_without_it(book):
    """To the translator always, to the editor where the English still has the case."""
    from harness.tests.test_generate import ruled
    name, declined = nfd("Мээ́мђын"), nfd("Мээ́мђына")
    p = book / "tei" / "chukchi-1-062.xml"
    p.write_text(p.read_text().replace(nfd("Въ пологу"), nfd("Въ ") + declined), encoding="utf-8")
    d = book / "review" / "1-062"
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.json").write_text(json.dumps({"lines": {"1": {"native": declined}}}))
    ruled(book, "dictionary", f"{name} | | | a male name", f"{declined} | {name} | |", by="ed")
    said = f"@plain {keyed(declined, book)}={keyed(name, book)}\n"
    b = cut(book)["batches"][0]
    assert said in R._rendered(book, b)[0]
    u = translation.units(book, "1-062")[1]
    (book / "edition" / "translations").mkdir(parents=True, exist_ok=True)
    for en, told in ((f"In {declined}’s² he sits.", True), (f"In {name}’s² he sits.", False)):
        (book / "edition" / "translations" / "chukchi-1-062.json").write_text(json.dumps(
            {"ref": "1-062", "resp": "#llm", "units": [
                {"src": u["src"], "kind": u["kind"], "en": en, "by": BY}]}), encoding="utf-8")
        given = R._rendered(book, b | {"agent": "english-editor", "asks": ["1-062.2"]})[0]
        assert (said in given) is told
