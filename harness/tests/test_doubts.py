"""What is still asked of the editor about a reading, and what an answer does: it is kept on
its line, that line alone becomes theirs, and the rest of the page stays the model's."""
from __future__ import annotations

import json
import shutil

import pytest
from lxml import etree

from harness import hand
from harness import rulings_db as db
from harness.accept import accept
from harness.cli import main
from harness.detectors import native_corpus_context, unconfirmed_context
from harness.doubts import answer, asked, rule, unread
from harness.generate import build
from harness.lines import page_lines
from harness.readings import checked, text_source
from harness.review import load_decisions
from harness.tei_html import render
from harness.tests.test_english import key, workspace  # noqa: F401
from harness.tests.test_lookup import nfd
from harness.tests.test_readings import REF, TEXT, _line_text, _page
from harness.validate import Report, _rule_line_and_division, _rule_provenance

M = "model:a"


def second(root, i, form, read):
    """The blind reader's answer for the one word asked about on a line."""
    from harness import strips
    at = next(w["place"] for w in strips.kept(REF, root) if w["line"] == str(i)
              and w["form"] == nfd(form))
    strips.record(REF, root, at, read, M)


def text(root) -> dict[int, str]:
    return {r["index"]: r["text"] for r in
            page_lines(text_source(REF, root)[0], root, ref=REF)}


@pytest.fixture
def root(tmp_path):
    """Three lines read by a model: a native word, plain prose, and a doubt."""
    _page(tmp_path, flag=None)
    _line_text(tmp_path, 2, "a doubtful line", doubt={"doubtful": "or doubtfui"})
    return tmp_path


def test_a_doubt_goes_to_the_second_reader_and_to_the_editor_only_where_they_differ(root):
    assert asked(REF, root) == [] and [w["form"] for w in unread(REF, root)] == ["doubtful"]
    second(root, 2, "doubtful", "a doubtful line")
    assert asked(REF, root) == [] and unread(REF, root) == []
    second(root, 2, "doubtful", "a doubtfui line")
    row, = asked(REF, root)
    assert (row["line"], row["ask"], row["form"], row["second"], row["why"]) == (
        "2", "letters", "doubtful", "a doubtfui line", "or doubtfui")


@pytest.mark.parametrize("typed", ["\u00b4", "\u2032"])
def test_a_stress_typed_as_its_lookalike_is_no_second_reading(root, typed):
    second(root, 2, "doubtful", f"a do{typed}ubtful line")
    row, = asked(REF, root)
    assert row["second"] == "a do\u02caubtful line"


@pytest.mark.parametrize("line,form,read,want", [
    ("the (doubtful) line", "doubtful", "doubtfui", "the (doubtfui) line"),
    # The strip showed the whole word, so the whole word is what was read.
    ("a half-doubtful line", "doubtful", "half-doubtfui", "a half-doubtfui line"),
    # More was read than asked about, and what was read places itself.
    ("a doubtful line, and more", "doubtful", "a doubtfui line", "a doubtfui line, and more"),
    ("one two three", "two three", "tvvo three", "one tvvo three"),
    # A mark was what was asked about.
    ("he went, home", "went,", "went.", "he went. home"),
    # Nothing to set in, or nowhere to set it: the line as it is.
    ("a doubtful line", "absent", "x", "a doubtful line"),
    ("a doubtful line", "doubtful", "", "a doubtful line"),
])
def test_a_second_reading_is_set_into_the_line_and_touches_nothing_else(line, form, read, want):
    from harness.doubts import as_second
    assert as_second(line, form, read) == want


def test_a_doubt_that_names_no_word_is_refused_on_a_page_being_read(root):
    from harness.accept import questions
    _line_text(root, 1, TEXT[1], note="smudged", **{"class": "doubt"})
    assert [q["issue"] for q in questions(REF, root)] == ["a doubt names no word"]


def test_an_answer_is_kept_on_its_line_and_goes_into_the_text(root):
    accept(REF, root, commit=True)
    second(root, 2, "doubtful", "a doubtfui line")
    dry = answer(REF, 2, root, text="a settled line")
    assert dry["was"] == "a doubtful line" and not dry["written"]
    assert text(root)[2] == "a doubtful line" and not load_decisions(REF, root)
    answer(REF, 2, root, text="a settled line", note="seen", commit=True)
    assert text(root) == {0: nfd(TEXT[0]), 1: TEXT[1], 2: "a settled line"}
    assert load_decisions(REF, root) == {
        2: {"text": "a settled line", "edited": True, "note": "seen"}}
    assert asked(REF, root) == []
    # A page accepted again keeps what was answered on it.
    accept(REF, root, commit=True)
    assert text(root)[2] == "a settled line"


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_kept_word_the_editor_lets_stand_is_as_printed_on_their_word(root):
    _line_text(root, 2, "a doubtfui line", as_printed={"doubtfui": "an i, seen at 2x"})
    db.create(root)
    accept(REF, root, commit=True)
    second(root, 2, "doubtfui", "a doubtful line")
    answer(REF, 2, root, commit=True)
    got, = db.read(root, "as_printed")
    assert (got["form"], got["by"], got["review"]) == ("doubtfui", "ed", "ed")


def test_a_line_can_be_answered_as_it_stands(root):
    accept(REF, root, commit=True)
    answer(REF, 2, root, commit=True)
    assert load_decisions(REF, root)[2] == {"text": "a doubtful line", "edited": False}


def test_an_answer_the_notation_does_not_allow_is_refused(root):
    accept(REF, root, commit=True)
    with pytest.raises(ValueError, match="unlicensed"):
        answer(REF, 1, root, text="a pla\u0306in line", commit=True)
    with pytest.raises(ValueError, match="no line 9"):
        answer(REF, 9, root)


def test_only_the_answered_line_is_the_editors(root):
    """On the page, in the validator, and in the confirmed counts."""
    accept(REF, root, commit=True)
    assert checked(REF, root) == frozenset()
    assert not native_corpus_context(root)
    assert [r["token"] for r in unconfirmed_context(root, batch=True)] == [nfd("Uweˊlen")]
    answer(REF, 0, root, commit=True)
    assert checked(REF, root) == {0}
    assert [r["token"] for r in native_corpus_context(root)] == [nfd("Uweˊlen")]
    assert not unconfirmed_context(root, batch=True)

    tei, _ = build(REF, root)
    assert '<body resp="#llm">' in tei
    (root / "tei").mkdir(exist_ok=True)
    (root / "tei/chukchi-1-060.xml").write_text(tei, encoding="utf-8")
    doc = render(root / "tei/chukchi-1-060.xml", text_root=root)
    assert (doc["unreviewed"], doc["checked_lines"]) == (True, 1)
    before, _, after = tei.partition('<lb resp="#ed"/>')
    mine, _, rest = after.partition('<lb resp="#llm"/>')
    assert "Uwe" in mine and TEXT[1] not in mine and TEXT[1] in rest
    r = Report()
    tree, ctx = etree.fromstring(tei.encode()), {"page_ref": REF, "root": str(root)}
    q = lambda n: f"{{http://www.tei-c.org/ns/1.0}}{n}"            # noqa: E731
    _rule_provenance(tree, q, ctx, r)
    _rule_line_and_division(tree, q, ctx, r)
    assert not [e for e in r.errors if "language" not in e and "lang" not in e]


def test_a_page_may_not_claim_a_line_nobody_answered(root):
    accept(REF, root, commit=True)
    answer(REF, 0, root, commit=True)
    tei, _ = build(REF, root)
    (root / "review" / REF / "decision.json").unlink()
    r = Report()
    q = lambda n: f"{{http://www.tei-c.org/ns/1.0}}{n}"            # noqa: E731
    _rule_line_and_division(etree.fromstring(tei.encode()), q,
                            {"page_ref": REF, "root": str(root)}, r)
    assert any("answered" in e for e in r.errors)


def test_a_line_of_a_finished_page_is_corrected_in_both_its_files(root):
    accept(REF, root, commit=True)
    (root / "gt/ocr").mkdir(parents=True, exist_ok=True)
    (root / "llm/ocr/chukchi-1-060.xml").rename(root / "gt/ocr/chukchi-1-060.xml")
    assert checked(REF, root) is None
    rep = answer(REF, 1, root, text="a corrected line", commit=True)
    assert rep["was"] == TEXT[1] and text(root)[1] == "a corrected line"
    assert load_decisions(REF, root)[1]["text"] == "a corrected line"
    assert main(["reading", "check", "--text", REF, "--root", str(root)]) in (0, 2)


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_misprint_is_the_editors_to_approve_or_turn_down(root, capsys):
    _line_text(root, 1, "a plian line of prose", misprint={"plian": "plain"})
    accept(REF, root, commit=True)
    db.create(root)
    row, = asked(REF, root)
    assert (row["ask"], row["form"], row["other"]) == ("misprint", "plian", "plain")
    argv = ["reading", "answer", REF, "1", "--root", str(root)]
    assert main([*argv, "--misprint", "plian => plain", "--commit"]) == 0
    got, = db.read(root, "misprint")
    assert (got["printed"], got["corrected"], got["by"], got["review"]) == (
        "plian", "plain", "ed", "ed")
    assert asked(REF, root) == [] and not load_decisions(REF, root)
    # Turned down after all: the row goes, and the word stands as meant.
    assert main([*argv, "--meant", "plian => his spelling", "--commit"]) == 0
    assert db.read(root, "misprint") == [] and asked(REF, root) == []
    got, = db.read(root, "as_printed")
    assert (got["form"], got["note"], got["review"]) == ("plian", "his spelling", "ed")
    # Dismissed: no ruling either way, and it is not asked again.
    assert main([*argv, "--dismiss", "plian", "--commit"]) == 0
    assert not db.read(root, "as_printed") and asked(REF, root) == []


def test_a_misprint_in_a_native_word_is_asked_about_first_and_by_its_name(root):
    _line_text(root, 0, nfd("the camp of Uweˊlnn was"), resolved="U+02CA",
               misprint={nfd("Uweˊlnn"): nfd("Uweˊlen")})
    _line_text(root, 1, "a plian line of prose", misprint={"plian": "plain"})
    accept(REF, root, commit=True)
    assert [q["ask"] for q in asked(REF, root)] == ["native misprint", "misprint"]


def test_the_list_is_over_pages_nobody_has_checked_whole(root, capsys):
    accept(REF, root, commit=True)
    second(root, 2, "doubtful", "a doubtfui line")
    assert main(["reading", "doubts", "--all", "--json", "--root", str(root)]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert "doubtfui" in json.dumps(doc, ensure_ascii=False)


def test_a_line_boxed_on_a_finished_page_goes_in_where_it_is_read(root):
    """It has no text until it is answered; then every key moves with its line."""
    from harness import fixes
    from harness.tests.conftest import add_lines
    (root / "gt/ocr").mkdir(parents=True)
    accept(REF, root, commit=True)
    (root / "llm/ocr/chukchi-1-060.xml").rename(root / "gt/ocr/chukchi-1-060.xml")
    answer(REF, 0, root, note="first", commit=True)
    # Above every line of the page, and below them all.
    boxes = [{"x0": 100, "y0": y, "x1": 900, "y1": y + 40} for y in (160, 800)]
    add_lines(root, REF, boxes)
    assert answer(REF, 3, root, text="17", commit=True)["line"] == 0
    assert text(root) == {0: "17", 1: nfd(TEXT[0]), 2: TEXT[1], 3: "a doubtful line", 4: ""}
    assert {i: v["text"] for i, v in load_decisions(REF, root).items()} == {
        0: "17", 1: nfd(TEXT[0])}
    proposal = json.loads((root / "review" / REF / "proposal.json").read_text())
    assert proposal["lines"]["1"]["text"] == TEXT[0]
    assert [r["box"][1] for r in fixes.load(REF, root)] == [800]


def test_the_screen_shows_the_two_readings_and_the_native_words(root):
    from harness.tests.conftest import PROJECT
    from harness.tests.test_issue_page import Session
    (root / "config").mkdir(exist_ok=True)
    shutil.copy(PROJECT / "config/marks.json", root / "config")
    _line_text(root, 2, "the Uweˊlen line", native="Uweˊlen",
               resolved="ˊ = U+02CA", doubt={"Uweˊlen": "or Uwaˊlen"})
    accept(REF, root, commit=True)
    path = root / "review" / REF / "proposal.json"
    said = json.loads(path.read_text())
    said["lines"]["2"]["as_typed"] = "the {uwe'len} line"
    path.write_text(json.dumps(said), encoding="utf-8")
    second(root, 2, "Uweˊlen", "the Uwaˊlen line")
    with Session([], root) as s:
        html, tags = s.get(f"/questions/{REF}"), s.get(f"/natives/{REF}")
    assert "or Uwaˊlen" in html and "second reader: <b>the Uwaˊlen line</b>" in html
    # What its native words are takes the whole book to say, and comes after the lines.
    assert ">NATIVE<" not in html and 'data-line="2"' in tags
    assert ">NATIVE<" in tags and "ns-new" in tags
    # Where the letters came from a key, the page says so and shows it.
    assert ">CORPUS<" in html and "<b>{uwe&#39;len}</b>" in html.replace("'", "&#39;")


def test_a_listed_line_that_is_not_there_is_refused_before_anything_is_served(
        root, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("harness.web.serve.serve", lambda *a, **k: pytest.fail("served"))
    accept(REF, root, commit=True)
    todo = tmp_path / "todo.txt"
    todo.write_text("1-060:9 look\n", encoding="utf-8")
    assert main(["reading", "edit", "--issues", str(todo), "--root", str(root)]) == 2
    assert "no line 9" in capsys.readouterr().err


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_misprint_its_line_does_not_print_is_refused(root):
    from harness.doubts import rule
    db.create(root)
    accept(REF, root, commit=True)
    with pytest.raises(ValueError, match="0 times"):
        rule(REF, 1, root, "xyz => abc", meant=False, commit=True)
    assert not db.read(root, "misprint")


# --- what an answer given by command may type --------------------------------------------

@pytest.fixture
def native(root):
    (root / "config/marks.json").write_text(json.dumps(
        {"contrasts": [], "_none": "a test's", "rare_max_pct": 1.0, "min_types": 1}))
    accept(REF, root, commit=True)
    return root


@pytest.mark.parametrize("typed, says", [
    ("the camp of Uweˊlen was", r"is typed: write \{Uwe'len\}"),      # the book has it
    ("the camp of Uwéˊlen was", r"the book has \{Uwe'len\}"),          # near one it has
    ("the camp of Kereˊtkuñ was", "no page of the book has it"),       # near none
    ("the cаmp was", "mixes two alphabets"),                           # a Cyrillic а
    ("the camp of Ke'let was", "straight"),                            # ' for the stress
])
def test_a_command_types_no_native_word_and_no_lookalike(native, typed, says):
    was = text(native)[1]
    with pytest.raises(ValueError, match=says):
        answer(REF, 1, native, text=nfd(typed), commit=True, strict=True)
    assert text(native)[1] == was


def test_a_command_spells_a_word_by_its_key_and_a_new_one_after_a_question_mark(native):
    got = answer(REF, 1, native, text="the camp of {Uwe'len} and {?Kere'tkun}", strict=True)
    assert got["now"] == nfd("the camp of Uweˊlen and Kereˊtkun")


def test_a_word_already_on_the_line_may_be_typed_again(native):
    line = text(native)[0]
    assert answer(REF, 0, native, text=line.replace("camp", "tent"), strict=True)["now"] \
        == line.replace("camp", "tent")


def test_the_screens_answer_goes_in_and_says_what_looks_a_slip(native):
    """The editor types what stands on the scan: it is told, never refused."""
    def save(typed):
        got = hand.save(REF, [{"index": 1, "prior": text(native)[1], "text": nfd(typed)}], native)
        assert text(native)[1] == nfd(typed)
        return [x["why"] for x in got["strange"]]
    slip = nfd("Uwéˊlen") + ": no page of the book has it; the book has " + nfd("Uweˊlen")
    assert save("the camp of Uwéˊlen was") == [slip]
    assert save("the camp was") == []
    assert save("the camp of Uwéˊlen was") == [slip], "writing a slip makes it no word"
    assert save("the camp of Uweˊlen was") == []


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_misprints_correction_is_held_to_the_same(native):
    db.create(native)
    said = nfd("Uweˊlen => Uwéˊlen")
    with pytest.raises(ValueError, match=r"the book has \{Uwe'len\}"):
        rule(REF, 0, native, said, meant=False, commit=True, strict=True)
    assert not db.read(native, "misprint")
    assert rule(REF, 0, native, said, meant=False)[0]["said"] == nfd("Uwéˊlen")


def test_the_printed_side_of_a_misprint_may_be_typed_where_a_line_breaks_it(native, monkeypatch):
    """`Пічву́-` and `чінъ`: neither line has the word whole."""
    db.create(native)
    monkeypatch.setattr(db, "misplaced", lambda *a: "")
    typed = nfd("Uwéˊlen")
    got = rule(REF, 0, native, f"{typed} => {{Uwe'len}}", meant=False, strict=True)
    assert got[0]["said"] == nfd("Uweˊlen")
    with pytest.raises(ValueError, match="no page of the book"):
        rule(REF, 0, native, f"{typed} => {nfd('Uwëˊlen')}", meant=False, strict=True)


def test_a_lookalike_the_book_has_a_rule_for_is_put_right_unsaid(workspace):  # noqa: F811
    """The *Materials*: a Latin letter in a Cyrillic word is the Cyrillic one."""
    from harness.tests.test_names import REF as PAGE
    at = next(r["index"] for r in page_lines(text_source(PAGE, workspace)[0], workspace, ref=PAGE)
              if "Слово" in r["text"])
    assert answer(PAGE, at, workspace, text="Cлoво мужa", strict=True)["now"] == "Слово мужа"
    with pytest.raises(ValueError, match="mixes two"):      # Latin, alone past the ’
        answer(PAGE, at, workspace, text=f"{key(workspace)}’a", strict=True)
    with pytest.raises(ValueError, match="straight"):
        answer(PAGE, at, workspace, text=f"{key(workspace)}'а", strict=True)
