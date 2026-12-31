"""A command that lists forms prints beside each the key that names it."""
from __future__ import annotations

import json

import pytest

from harness.cli import main
from harness.names import anywhere, expand
from harness.tests.test_entities import entry
from harness.tests.test_names import CHUKCHEE, MATERIALS, REF, nfd, small

LINES = ("They came to Uweˊlen, the reindeer-raˊn, in", "spring with keˊlet and keˊlɪt there.")


def _json(capsys, root, *argv):
    capsys.readouterr()
    main([*argv, "--root", str(root), "--json"])
    got = capsys.readouterr()
    assert got.out, got.err
    return json.loads(got.out)


def _rows(doc, column):
    """Every record in a document that has `column`."""
    if isinstance(doc, dict):
        if column in doc:
            yield doc
        doc = list(doc.values())
    if isinstance(doc, list):
        for d in doc:
            yield from _rows(d, column)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "config/marks.json").write_text((CHUKCHEE / "config/marks.json").read_text())
    small(tmp_path, *LINES)
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "no", "ckt")])
    return tmp_path


@pytest.mark.parametrize("argv, column", [
    (("reading", "counts", "native"), "form"),
    (("ruling", "open", REF, "--kind", "word"), "form"),
    (("reading", "context", REF), "text"),
    (("ruling", "open", REF, "--kind", "compound"), "form"),
    (("text", "show", REF, "--words"), "text"),
    (("entity", "show", "place:uelen"), "form")])
def test_each_listed_form_has_its_key(root, capsys, argv, column):
    rows = [{**r, "key": r.get("key", r.get("row"))}
            for r in _rows(_json(capsys, root, *argv), column) if "key" in r or "row" in r]
    named = [r for r in rows if r["key"]]
    assert named
    for r in named:
        assert anywhere(root, r["key"]) == nfd(r[column]).strip(",.")


def test_a_word_spelled_two_ways_has_a_key_for_each_in_a_pages_terms(root, capsys):
    rows = [r for r in _rows(_json(capsys, root, "reading", "context", REF), "text")
            if "key" in r]
    assert {"ke'let", "ke'li_t"} <= {r["key"] for r in rows}


def test_a_line_copied_from_the_worklist_comes_back_as_printed(root, capsys):
    from harness import questions as Q
    text = Q.full("word", Q.ask(root, [REF], ("word",))["word"], root)[0][
        "occurrences"][0]["text"]
    assert "{Uwe'len}" in text
    assert expand(text, root).text == nfd(" / ".join(LINES))


def test_the_other_books_form_carries_its_book(capsys, monkeypatch, tmp_path):
    from harness import counterpart
    monkeypatch.setattr(counterpart, "record_shown", lambda *a, **k: None)
    form = nfd("Та́н̀ӈен")
    rows = list(_rows(_json(capsys, MATERIALS, "reading", "counterpart", "1-126", form),
                      "counterpart_key"))
    assert rows
    assert expand("{" + rows[0]["counterpart_key"] + "}", MATERIALS).text \
        == rows[0]["counterpart"]
    assert "dictionaries" in rows[0]


def test_a_translators_batch_names_its_native_forms():
    """What an agent is handed of a real page comes back the text it was cut from."""
    from harness import english_rounds, translation
    from harness.english import handle
    units = translation.units(MATERIALS, "1-126")
    assert any(u["native"] for u in units)
    src = {handle("1-126", n): u["src"] for n, u in enumerate(units, 1)}
    given, _ = english_rounds._rendered(MATERIALS, {
        "agent": "translator", "asks": list(src), "src": src,
        "tales": [{"tale": "x", "title": "", "title_en": "", "titles": {}, "blocks": list(src)}]})
    for u, block in zip(units, given.split("\n## ")[1:], strict=True):
        body = block.split("\n\n", 1)[1].strip("\n")
        e = expand(body, MATERIALS)
        assert e.refused == [] and e.text == nfd(u["text"]).strip("\n")
        assert not any(f in body for f in u["native"] if not f.isascii() and "\u0301" in f)


def test_a_word_a_line_end_broke_is_listed_as_its_row_names_it(tmp_path, capsys):
    """A row of `rulings/hyphen` names the word with its native letters by key."""
    (tmp_path / "config/marks.json").write_text((CHUKCHEE / "config/marks.json").read_text())
    small(tmp_path, nfd("They came to the reindeer keˊlet-"), nfd("vaˊɪrg̣ɪn in the spring."))
    row, = _rows(_json(capsys, tmp_path, "ruling", "open", REF, "--kind", "hyphen"), "write_as")
    assert row["write_as"].startswith("{") and expand(row["write_as"], tmp_path).refused == []
    assert expand(row["write_as"], tmp_path).text == row["word"]
