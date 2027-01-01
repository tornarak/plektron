"""The English in the joined book (`harness/tei_english.py`): beside each block, joined where
the page turn cut it, and either language taken by itself."""
from __future__ import annotations

import copy
import json
import shutil
import unicodedata
from pathlib import Path

import pytest
from lxml import etree

from harness import schema, tei_book, tei_english, translation
from harness.ns import TEI_NS
from harness.tests.test_tei_book import NS, XML_ID, _said, small  # noqa: F401
from harness.tests.test_translation import MADE

needs_dolt = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
FORM = unicodedata.normalize("NFD", "тэткэ́јуӈ")
SEG = f'{{{TEI_NS}}}seg[@type="translation"]'
ONE = f"""<pb n="1"/>
<p><label>1.</label></p>
<p>Жилъ <rs ref="people:koryak" resp="#mz">корякъ</rs><ref type="note" n="1" resp="#mz">¹</ref>.</p>
<note type="commentary" n="2" place="end"><label>2 (стр. 6).</label> <foreign xml:lang="ckt" resp="#llm">{FORM}</foreign> «сила».</note>
<p><foreign xml:lang="ckt" resp="#llm">{FORM}</foreign></p>
<p part="I">Онъ пошелъ</p>
<note n="1" place="bottom">Извѣстія.</note>"""
TWO = '<pb n="2"/><p part="F">домой.</p><p>Конецъ.</p>'


def _file(root: Path, ref: str, body: str) -> Path:
    p = root / "tei" / f"chukchi-{ref}.xml"
    p.write_text(unicodedata.normalize("NFD", (
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc/></teiHeader><text xml:lang="ru"><body>'
        f"{body}</body></text></TEI>")), encoding="utf-8")
    alto = root / "gt" / "ocr" / "chukchi-1-021.xml"
    (root / "gt" / "ocr" / f"chukchi-{ref}.xml").write_text(alto.read_text())
    return p


def _translate(root: Path, ref: str, said: list[str | None]) -> None:
    """English for each block of the page in turn, None where there is nothing to say."""
    got = [u for u in translation.blocks(root / "tei" / f"chukchi-{ref}.xml")
           if translation.key(u)]
    assert len(got) == len(said)
    d = root / "edition" / "translations"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"chukchi-{ref}.json").write_text(unicodedata.normalize("NFD", json.dumps(
        {"ref": ref, "resp": "#llm", "units": [
            MADE | {"src": translation.key(u), "kind": translation.kind(u), "en": en}
            for u, en in zip(got, said, strict=True) if en]}, ensure_ascii=False)), encoding="utf-8")


@pytest.fixture
def russian(small: Path) -> Path:  # noqa: F811
    from conftest import write_project

    from harness.tests.test_entities import entry
    write_project(small)
    manifest = small / "project.json"
    manifest.write_text(json.dumps(json.loads(manifest.read_text()) | {"lang": "ru"}))
    entry(small, "people:koryak", canonical="Koryak")
    _file(small, "1-021", ONE)
    _file(small, "1-022", TWO)
    said = small / "review" / "1-021" / "proposal.json"         # the reader's list of them
    said.parent.mkdir(parents=True)
    said.write_text(json.dumps({"lines": {"l": {"native": FORM}}}))
    _translate(small, "1-021", [
        "There lived {{корякъ|a Koryak}}¹ ⟦Tr. As among the [[people:koryak]].⟧.\n\nHe was old.",
        f"{FORM}, “strength”.", None, "He went", "Proceedings."])
    _translate(small, "1-022", ["home.\n\nHe slept.", "The end."])
    return small


def _build(root: Path):
    got = tei_book.build(root)
    assert schema.check(got.doc, root) == []
    return got


def _blocks(doc, tag: str = "p") -> list:
    return doc.xpath(f"//t:body//t:{tag}", namespaces=NS)


def test_each_block_has_its_english_after_its_own_words(russian):
    doc = _build(russian).doc
    p = next(p for p in _blocks(doc) if _said(p).startswith("Жилъ"))
    first, second = p.findall(SEG)
    assert first.get("{http://www.w3.org/XML/1998/namespace}lang") == "en"
    assert first.get("resp") == "#llm" and _said(second) == "He was old."
    rs = first.find("t:rs", NS)
    assert (rs.get("ref"), rs.get("resp"), rs.text) == ("people:koryak", "#mz", "a Koryak")
    assert first.find("t:ref", NS).get("target") == "#note-1-021-1"
    note = first.find("t:note[@type='translator']", NS)
    assert note.get("resp") == "#llm" and _said(note) == "As among the Koryak."
    assert note.find("t:ref", NS).get("target") == "#people.koryak"
    foot, = doc.xpath("//t:note[@place='bottom']", namespaces=NS)
    assert _said(foot.find(SEG)) == "Proceedings."


def test_a_native_form_in_the_english_points_at_its_entry(russian):
    doc = _build(russian).doc
    note, = doc.xpath("//t:note[@type='commentary']", namespaces=NS)
    own, english = note.xpath(".//t:foreign", namespaces=NS)
    assert own.get("corresp") and english.get("corresp") == own.get("corresp")
    assert _said(note.find("t:label", NS).find(SEG)) == "2 (line 6)."


def test_a_phrase_in_the_english_is_marked_as_in_the_books_own_words(russian):
    """The English holds the words alone, and no page says they are a phrase there."""
    from harness.targets import word_id
    from harness.tests.test_tei_book import ruled
    two = unicodedata.normalize("NFD", "ыннэ́н тумгын")
    a, b = (f'<foreign xml:lang="ckt" resp="#llm">{w}</foreign>' for w in two.split())
    ruled(russian, "dictionary", f"{two} | | “one comrade” |")
    _file(russian, "1-022", f'<pb n="2"/><p part="F">домой.</p>'
                            f'<p>Вотъ <phr resp="#llm">{a} {b}</phr>.</p>')
    said = russian / "review" / "1-022" / "proposal.json"
    said.parent.mkdir(parents=True)
    said.write_text(json.dumps({"lines": {"l": {"native": two}}}))
    _translate(russian, "1-022", ["home.", f"Here is {two}, he said."])
    own, english = _build(russian).doc.xpath("//t:body//t:phr", namespaces=NS)
    assert own.get("corresp") == english.get("corresp") == f"#{word_id(two)}"
    assert (english.get("resp"), _said(english), english.tail) == ("#mz", two, ", he said.")


def test_a_paragraph_the_page_turn_cut_is_one_in_both_languages(russian):
    p = next(p for p in _blocks(_build(russian).doc) if _said(p).startswith("Онъ"))
    first, second = p.findall(SEG)
    assert [_said(first), _said(second)] == ["He went home.", "He slept."]
    assert first.find("t:anchor", NS).get("corresp") == "#leaf-1-022"
    assert " ".join((p.text + p.find("t:pb", NS).tail).split()) == unicodedata.normalize("NFD", "Онъ пошелъ домой.")


def test_english_alone_keeps_the_page_marks_and_what_was_never_russian(russian):
    doc = tei_english.one(_build(russian).doc, "en")
    assert schema.check(doc, russian) == []
    text = doc.find("t:text", NS)
    assert text.get("{http://www.w3.org/XML/1998/namespace}lang") == "en"
    said = [_said(p) for p in _blocks(doc)]
    assert said[-5:] == ["He was old.", FORM, "He went home.", "He slept.", "The end."]
    turn = next(p for p in _blocks(doc) if _said(p) == "He went home.")
    pb = turn.find("t:pb", NS)
    assert pb.get(XML_ID) == "leaf-1-022" and pb.getprevious() is None and turn.text == "He went"
    assert not doc.xpath("//t:seg[@type='translation'] | //t:anchor", namespaces=NS)
    body = "".join(doc.find("t:text/t:body", NS).itertext()).replace(FORM, "")
    assert not any("\u0400" <= c <= "\u04ff" for c in body), body


def test_a_footnote_run_over_says_in_english_where_the_page_turns(russian):
    _file(russian, "1-022", TWO + '<note place="bottom">Общества.</note>')
    _translate(russian, "1-022", ["home.", "The end.", "Of the Society."])
    doc = tei_english.one(tei_book.build(russian).doc, "en")
    note, = doc.xpath("//t:note[@place='bottom']", namespaces=NS)
    turn, = note.iter(f"{{{TEI_NS}}}anchor")
    assert turn.get("corresp") == "#leaf-1-022" and turn.tail.strip() == "Of the Society."
    assert _said(note) == "Proceedings. Of the Society."


def test_what_stands_at_a_page_turn_stands_there_in_the_english(russian):
    """The untranscribed text at the head of each page, and a plate bound between two."""
    _file(russian, "1-022", '<pb n="2"/><gap reason="not transcribed" quantity="3"/>'
                            '<p part="M">домой</p>')
    _file(russian, "1-023", '<pb n="3"/><gap reason="not transcribed" quantity="4"/>'
                            '<p part="F">спать.</p>')
    _translate(russian, "1-022", ["home"])
    _translate(russian, "1-023", ["to sleep."])
    doc = tei_english.one(_build(russian).doc, "en")
    p = next(p for p in _blocks(doc) if _said(p) == "He went home to sleep.")
    assert [(etree.QName(k).localname, k.get("n") or k.get("quantity"), (k.tail or "").strip())
            for k in p] == [("pb", "2", ""), ("gap", "3", "home"),
                            ("pb", "3", ""), ("gap", "4", "to sleep.")]


def test_the_books_own_words_alone_are_as_they_were_with_no_translation(russian):
    got = tei_english.one(_build(russian).doc, "ru")
    shutil.rmtree(russian / "edition" / "translations")
    was = _build(russian).doc
    path = "string(//t:text/t:body)"
    assert got.xpath(path, namespaces=NS).split() == was.xpath(path, namespaces=NS).split()
    assert not got.xpath("//t:seg[@type='translation']", namespaces=NS)


def test_a_block_with_no_english_is_said_and_stays_in_its_language(russian):
    _translate(russian, "1-022", ["home.", None])
    got = _build(russian)
    assert [p for p in got.problems if p["why"] == "it has no English"] == [
        {"page": "1-022", "what": "Конецъ.", "why": "it has no English"}]
    p = next(p for p in _blocks(tei_english.one(got.doc, "en")) if _said(p) == "Конецъ.")
    assert p.get("{http://www.w3.org/XML/1998/namespace}lang") == "ru"


@needs_dolt
def test_the_editors_note_goes_with_its_words_and_a_draft_does_not(russian):
    from harness import editorial
    from harness import rulings_db as db
    db.create(russian)
    add = lambda *a: editorial.add(russian, *a, commit=True)
    add("1-022", "", "The end", "of the book", "ed")
    add("1-022", "", "домой", "to his tent", "ed")
    add("1-021", "", "Proceedings", "a draft", "model:x")
    doc = _build(russian).doc
    notes = doc.xpath("//t:note[@type='editorial']", namespaces=NS)
    assert {_said(n) for n in notes} == {"The end of the book", 
                                          unicodedata.normalize("NFD", "домой to his tent")}
    assert {n.get("resp") for n in notes} == {"#ed"}
    for keep in ("en", "ru"):
        kept = tei_english.one(copy.deepcopy(doc), keep)
        assert len(kept.xpath("//t:note[@type='editorial']", namespaces=NS)) == 2


@pytest.mark.parametrize("xml, at, under", [
    ("<p>as follows: —</p>TABLE", "t:p", True),
    ("<p>It is so.</p>TABLE", "t:p", False),
    ("TABLE", "t:table/t:row/t:cell", True)])
def test_a_note_does_not_part_a_table_from_its_words_or_crowd_a_cell(xml, at, under):
    table = "<table><row><cell>x</cell><cell>y</cell></row></table>"
    body = etree.fromstring(f'<body xmlns="{TEI_NS}">{xml.replace("TABLE", table)}</body>')
    said = tei_english.English.__new__(tei_english.English)
    said.of, said.words, said.kept = {}, [], False
    said.on = {body.find(at, NS): [said._note("editorial", "", "one"),
                                   said._note("editorial", "", "two")]}
    said.fill(lambda words: [tei_english._make("p", words)])
    said.lay(body, [], "en")
    notes = body.find("t:table", NS).xpath("following-sibling::t:note", namespaces=NS)
    assert [n.text for n in notes] == ["one", "two"] * under


def test_a_heading_takes_the_contents_english(russian):
    (russian / "edition" / "toc.json").write_text(json.dumps([
        {"id": "s1", "level": 1, "number": "1", "title": "Сказка", "title_en": "A Tale",
         "page_start": 1}], ensure_ascii=False), encoding="utf-8")
    p = russian / "tei" / "chukchi-1-021.xml"
    p.write_text(p.read_text(encoding="utf-8").replace(
        "<p><label>1.</label></p>", '<milestone unit="chapter" n="s1"/><p>1.</p>'
        "<p><label>Сказка</label></p>"), encoding="utf-8")
    doc = _build(russian).doc
    assert [_said(h) for h in _blocks(doc, "head")] == ["1.", "СказкаA Tale"]
    assert [_said(h) for h in _blocks(tei_english.one(doc, "en"), "head")] == [
        "1.", "A Tale"]
    assert [_said(h) for h in _blocks(tei_english.one(doc, "ru"), "head")] == ["1.", "Сказка"]


def test_a_heading_below_the_native_text_takes_it_and_the_lines_above_stand(russian):
    (russian / "edition" / "toc.json").write_text(json.dumps([
        {"id": "s1", "level": 1, "number": "1", "title": "Сказка", "title_en": "A Tale",
         "page_start": 1}], ensure_ascii=False), encoding="utf-8")
    p = russian / "tei" / "chukchi-1-021.xml"
    p.write_text(p.read_text(encoding="utf-8").replace(
        "<p><label>1.</label></p>", f"""<milestone unit="chapter" n="s1"/><p>1.</p>
        <p><label type="heading"><foreign xml:lang="ckt" resp="#llm">{FORM}</foreign></label></p>
        <table><row><cell><foreign xml:lang="ckt" resp="#llm">{FORM}</foreign></cell></row></table>
        <p><label>Сказка</label></p>"""), encoding="utf-8")
    doc = tei_english.one(_build(russian).doc, "en")
    assert [_said(h) for h in _blocks(doc, "head")] == ["1.", FORM]
    label, = doc.xpath("//t:body//t:p/t:label[not(ancestor::t:note)]", namespaces=NS)
    assert _said(label) == "A Tale"


def test_a_book_with_no_translation_and_no_notes_is_untouched(small):  # noqa: F811
    doc = _build(small).doc
    assert not doc.xpath("//t:seg | //t:anchor", namespaces=NS)
