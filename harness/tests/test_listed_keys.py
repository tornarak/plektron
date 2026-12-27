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
    (("lexicon", "pending", REF, "--batch", "1"), "form"),
    (("reading", "context", REF), "text"),
    (("tei", "compounds", REF), "form"),
    (("text", "show", REF, "--words"), "text"),
    (("entity", "show", "place:uelen"), "form")])
def test_each_listed_form_has_its_key(root, capsys, argv, column):
    if argv[:2] == ("tei", "compounds"):
        main(["tei", "generate", REF, "--root", str(root)])
    rows = [r for r in _rows(_json(capsys, root, *argv), column) if "key" in r]
    named = [r for r in rows if r["key"]]
    assert named
    for r in named:
        assert anywhere(root, r["key"]) == nfd(r[column]).strip(",.")


def test_a_word_spelled_two_ways_has_a_key_for_each_in_a_pages_terms(root, capsys):
    rows = [r for r in _rows(_json(capsys, root, "reading", "context", REF), "text")
            if "key" in r]
    assert {"ke'let", "ke'li_t"} <= {r["key"] for r in rows}


def test_a_line_copied_from_the_worklist_comes_back_as_printed(root, capsys):
    doc = _json(capsys, root, "lexicon", "pending", REF, "--batch", "1")
    text = next(r["occurrences"][0]["text"] for r in _rows(doc, "occurrences")
                if isinstance(r["occurrences"], list))
    assert "{Uwe'len}" in text
    assert expand(text, root).text == nfd(" / ".join(LINES))


def test_the_other_books_form_carries_its_book(capsys, monkeypatch, tmp_path):
    from harness import counterpart
    monkeypatch.setattr(counterpart, "record_shown", lambda *a, **k: None)
    form = nfd("Та́н̀ӈен")
    rows = list(_rows(_json(capsys, MATERIALS, "lexicon", "counterpart", "1-126", form),
                      "counterpart_key"))
    assert rows
    assert expand("{" + rows[0]["counterpart_key"] + "}", MATERIALS).text \
        == rows[0]["counterpart"]


def test_a_translators_unit_names_its_native_forms(capsys):
    rows = [r for r in _rows(_json(capsys, MATERIALS, "translation", "units", "1-126"), "src")
            if r["native"]]
    assert rows
    from harness import translation
    plain = {u["src"]: u for u in translation.units(MATERIALS, "1-126")}
    for r in rows:
        if r["role"] == "translate":
            e = expand(r["text"], MATERIALS)
            assert e.refused == []
            assert e.text == nfd(plain[r["src"]]["text"])
            for f in plain[r["src"]]["native"]:
                assert f"{f} {{" in r["native"]


def test_a_word_a_line_end_broke_is_listed_as_its_row_names_it(tmp_path, capsys):
    """A row of `rulings/hyphen` names the word with its native letters by key."""
    (tmp_path / "config/marks.json").write_text((CHUKCHEE / "config/marks.json").read_text())
    small(tmp_path, nfd("They came to the reindeer keˊlet-"), nfd("vaˊɪrg̣ɪn in the spring."))
    row, = _rows(_json(capsys, tmp_path, "text", "hyphens", REF), "write_as")
    assert row["write_as"].startswith("{") and expand(row["write_as"], tmp_path).refused == []
    assert expand(row["write_as"], tmp_path).text == row["word"]
