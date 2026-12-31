"""A general reader, and the brief that tells it which book it is reading."""

import re
import unicodedata
from pathlib import Path

import pytest

from harness import brief as B
from harness.dispatch import CLAIM_BEGIN, CLAIM_END, reading_track, template
from harness.keying import rules
from harness.layout import workspace_root

REPO = Path(__file__).resolve().parent.parent.parent
WORKSPACE = REPO / "jesup"
CONTRACT = REPO / ".claude/agents/page-reader.md"
READ_BY_IT = [p.parent for p in sorted(WORKSPACE.glob("*/project.json"))
              if reading_track(p.parent).agent.name == CONTRACT.name]


def test_the_contract_is_no_books_in_particular():
    """What was true of one book alone went out to the next one's readers as a rule."""
    text = unicodedata.normalize("NFD", CONTRACT.read_text(encoding="utf-8"))
    for book in WORKSPACE.glob("*/project.json"):
        assert book.parent.name not in text
        letters = {c for c in rules(book.parent).inventory if not unicodedata.combining(c)}
        assert not letters & set(text), "a letter of one notation"
    assert not re.search(r"Chukch|Eskimo|Koryak|Bogoras|\b\d-\d{3}\b", text)


@pytest.mark.parametrize("root", READ_BY_IT, ids=lambda p: p.name)
def test_a_brief_lists_the_letters_the_checks_hold_the_text_to(root):
    said = B.letters(root)
    for c in rules(root).inventory:
        assert f"U+{ord(c):04X} |" in said, f"{c} is a letter of the book and not in its brief"
    for bad in rules(root).tier1_traps:
        assert f"U+{ord(bad):04X}" in said


@pytest.mark.parametrize("root", READ_BY_IT, ids=lambda p: p.name)
def test_every_command_of_the_brief_is_one_the_reference_describes(root):
    said = B.commands(root)
    assert [n for n in B.COMMANDS if f"### {n}" not in said] == []


@pytest.mark.parametrize("root", READ_BY_IT, ids=lambda p: p.name)
def test_the_prompt_names_the_book_and_no_page(root):
    prompt = template(REPO, (CLAIM_BEGIN, CLAIM_END), reading_track(root).doc)
    assert "reading claim --root {root}" in prompt
    assert not re.search(r"\b\d-\d{3}\b", prompt)


def _book(tmp_path, places):
    root = tmp_path / "ws/book"
    (root / "config").mkdir(parents=True)
    (root / "config/places.json").write_text(places, encoding="utf-8")
    return root


def test_a_page_is_told_where_to_look_and_never_what_it_will_find(monkeypatch, tmp_path):
    root = _book(tmp_path, '{"places": [{"find": "[uU]", "ask": "u or ᴜ?"}]}')
    real = rules(WORKSPACE / "bogoras-eskimo")
    monkeypatch.setattr(B, "rules", lambda _: real)
    texts = {0: "a man must run", 1: "(2) kuˊuk tahi muk, uˊtaxtuk.", 2: "the village of Uñiˊsak must"}
    got = B.places(texts, root)
    # A line of native words is taken whole, its unmarked ones too; in prose only the marked.
    assert got == [{"ask": "u or ᴜ?", "lines": {
        1: ["kuˊuk", "muk", "uˊtaxtuk"], 2: [unicodedata.normalize("NFD", "Uñiˊsak")]}}]
    assert "ᴜ" not in "".join(w for p in got for ws in p["lines"].values() for w in ws)


def test_a_line_no_machine_has_read_is_a_place_too(tmp_path):
    """A line split in review has no draft, and was left off the list without a word."""
    said = B.places_text({0: "a man", 1: "", 2: " "}, tmp_path)
    assert "lines 1, 2" in said and "none listed" not in said


def test_a_book_with_no_list_of_places_has_none(tmp_path):
    assert B.places({0: "kuˊuk"}, tmp_path) == []


def test_every_question_of_a_book_names_more_than_one_letter():
    """A question that names one letter is an answer, and two readers would give it back."""
    import json
    for p in WORKSPACE.glob("*/config/places.json"):
        for q in json.loads(p.read_text(encoding="utf-8"))["places"]:
            assert len(re.findall(r"`[^`]+`", q["ask"].split("?")[0] + q["ask"])) >= 2, q["ask"]
            re.compile(q["find"])


def test_a_recognizer_whose_alphabet_cannot_be_read_is_not_vouched_for(tmp_path):
    assert B.unwritable(tmp_path / "x.mlmodel", tmp_path) is None


def test_the_trained_recognizer_is_known_to_lack_the_letters_of_a_new_book():
    root = WORKSPACE / "bogoras-eskimo"
    model = workspace_root(root) / "models/text-rec/text-rec.safetensors"
    if not model.exists():
        pytest.skip("the recognizer is not in git")
    assert B.unwritable(model, root) == ["ʻ", "ᴜ"]
    assert B.unwritable(model, WORKSPACE / "bogoras-chukchee") == []


def test_a_book_with_nothing_to_tell_its_reader_is_refused(tmp_path):
    with pytest.raises(B.BriefError, match="reading.md"):
        B.brief(tmp_path)


def test_a_reader_cannot_take_a_page_and_miss_the_brief(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    from harness import dispatch
    from harness.cli import _reading
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config/reading.md").write_text("the rules", encoding="utf-8")
    monkeypatch.setattr(B, "brief", lambda root: "THE BRIEF")
    monkeypatch.setattr(dispatch, "reading_track", lambda root: None)
    monkeypatch.setattr(dispatch, "claim", lambda root, track: {"page_block": "THE PAGE"})
    a = SimpleNamespace(root=tmp_path, page_only=False, json=False)
    assert _reading.run_claim(a) == 0
    said = capsys.readouterr().out
    assert said.index("THE BRIEF") < said.index("THE PAGE")
    _reading.run_claim(SimpleNamespace(root=tmp_path, page_only=True, json=False))
    assert "THE BRIEF" not in capsys.readouterr().out

    def broken(root):
        raise B.BriefError("no drafts")
    taken = []
    monkeypatch.setattr(B, "brief", broken)
    monkeypatch.setattr(dispatch, "claim", lambda root, track: taken.append(1))
    with pytest.raises(Exception, match="no drafts"):
        _reading.run_claim(a)
    assert not taken, "a page was taken by a reader that was told nothing"
