"""A page read by hand from nothing to finished (`harness.hand`, `reading edit`): what the
editor saves is theirs and nothing else is, and a page they finish is checked text."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from harness import hand, judgements
from harness import rulings_db as db
from harness.accept import accept
from harness.doubts import answer, asked
from harness.readings import checked, text_source
from harness.review import load_decisions
from harness.tests.test_issue_page import HTTPError, Session
from harness.tests.test_lookup import nfd
from harness.tests.test_readings import REF, TEXT, _line_text, _page
from harness.twice import SECOND

DRAFTED = ["machine 0", "machine 1", "machine 2"]


@pytest.fixture
def root(tmp_path):
    """A page the recognizer has drafted and nobody has read."""
    _page(tmp_path)
    (tmp_path / "review" / REF / "proposal.json").unlink()
    return tmp_path


def words(root) -> list[str]:
    return [x["text"] for x in hand.page(REF, root)["lines"]]


def edit(i: int, text: str, prior: str, **more) -> dict:
    return {"index": i, "text": text, "prior": prior, **more}


def test_a_page_nobody_read_opens_on_the_draft_and_nothing_on_it_is_anyones(root):
    got = hand.page(REF, root)
    assert (got["store"], got["checked"]) == ("mz/ocr", False)
    assert words(root) == DRAFTED
    assert not any(x["yours"] for x in got["lines"])


def test_a_page_with_no_lines_says_how_to_get_them(tmp_path):
    with pytest.raises(ValueError, match="lines predict 1-061"):
        hand.page("1-061", tmp_path)


def test_a_saved_line_waits_on_its_page_and_no_text_is_written(root):
    rep = hand.save(REF, [edit(1, "a line I read", "machine 1", note="faint")], root)
    assert (rep["changed"], rep["finished"]) == ([1], False)
    assert words(root) == ["machine 0", "a line I read", "machine 2"]
    assert [x["yours"] for x in hand.page(REF, root)["lines"]] == [False, True, False]
    assert load_decisions(REF, root)[1]["note"] == "faint"
    assert not text_source(REF, root)[0].exists()


def test_what_looks_a_slip_goes_in_and_the_editor_is_told(root):
    """A Cyrillic а in an English word: nothing on the screen shows it."""
    rep = hand.save(REF, [edit(1, "the cаmp", "machine 1")], root)
    assert words(root)[1] == "the cаmp"
    assert rep["strange"] == [{"line": 1, "why": "cаmp mixes two alphabets"}]
    assert hand.save(REF, [edit(1, "the camp", "the cаmp")], root)["strange"] == []


def test_finishing_takes_the_rest_as_it_stands_and_makes_the_page_checked_text(root):
    hand.save(REF, [edit(1, "a line I read", "machine 1")], root)
    rep = hand.save(REF, [edit(0, "the first", "machine 0")], root, finish=True)
    assert rep["finished"]
    path, rank = text_source(REF, root)
    assert path.parent == root / "gt/ocr" and rank == "#gt"
    assert words(root) == ["the first", "a line I read", "machine 2"]
    assert checked(REF, root) is None and hand.page(REF, root)["checked"]


def test_a_page_an_agent_read_becomes_checked_text_only_when_finished(tmp_path):
    _page(tmp_path, flag=None)
    accept(REF, tmp_path, commit=True)
    hand.save(REF, [edit(1, "mine", TEXT[1])], tmp_path)
    assert text_source(REF, tmp_path)[0].parent == tmp_path / "llm/ocr"
    assert checked(REF, tmp_path) == {1} and words(tmp_path)[1] == "mine"
    hand.save(REF, [], tmp_path, finish=True)
    assert text_source(REF, tmp_path)[0].parent == tmp_path / "gt/ocr"
    assert words(tmp_path) == [nfd(TEXT[0]), "mine", TEXT[2]]
    # One text a page: the unreviewed one is gone, not left behind the checked one.
    assert not list((tmp_path / "llm/ocr").glob("*.xml"))


def test_a_reading_nobody_accepted_is_what_the_page_opens_on(tmp_path):
    _page(tmp_path)
    assert words(tmp_path) == [nfd(t) for t in TEXT]


def test_a_checked_page_is_corrected_a_line_at_a_time(root):
    hand.save(REF, [], root, finish=True)
    hand.save(REF, [edit(2, "put right", "machine 2")], root)
    assert words(root) == ["machine 0", "machine 1", "put right"]


@pytest.fixture
def mixed(root):
    """The page with its second line set first since its numbers were fixed."""
    from harness.fixes import freeze
    from harness.line_order import move_line
    freeze(REF, root)
    move_line(REF, 1, "before", 0, "read first", root, commit=True)
    return root


def test_a_finished_page_is_stored_as_it_is_read_and_its_answers_stay_on_their_lines(mixed):
    before = hand.page(REF, mixed)["lines"]
    assert [x["index"] for x in before] == [1, 0, 2]
    hand.save(REF, [edit(1, "the first", "machine 1", note="a stain"),
                    edit(0, "the second", "machine 0")], mixed)
    rep = hand.save(REF, [], mixed, finish=True)
    assert rep["moved"]
    after = hand.page(REF, mixed)["lines"]
    assert [(x["index"], x["text"], x["note"]) for x in after] == [
        (0, "the first", "a stain"), (1, "the second", ""), (2, "machine 2", "")]
    assert [x["line_id"] for x in after] == [x["line_id"] for x in before]
    assert load_decisions(REF, mixed)[0]["text"] == "the first"


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_waiting_misprint_follows_its_line_when_finishing_moves_it(mixed):
    db.create(mixed)
    hand.save(REF, [edit(1, "teh first", "machine 1", misprint="teh => the")], mixed)
    line_id = hand.page(REF, mixed)["lines"][0]["line_id"]
    assert hand.save(REF, [], mixed, finish=True)["refused"] == []
    assert [r["line"] for r in db.read(mixed, "misprint")] == [line_id]


@pytest.mark.parametrize("bad,why", [
    (edit(1, "x", "not what it says"), "changed under this page"),
    (edit(1, "  ", "machine 1"), "is empty"),
    (edit(9, "x", ""), "no line 9"),
    (edit(1, "a pla\u0306in line", "machine 1"), "unlicensed mark"),
    (edit(1, "x", "machine 1", misprint="no arrow"), "=>"),
])
def test_one_bad_line_and_nothing_is_written(root, bad, why):
    with pytest.raises(ValueError, match=why):
        hand.save(REF, [edit(0, "good", "machine 0"), bad], root)
    assert not load_decisions(REF, root)


def test_a_page_the_scan_shows_more_print_on_is_not_finished_and_loses_nothing(
        root, monkeypatch):
    monkeypatch.setattr("harness.accept.missing_print",
                        lambda *a: [{"vpos": 900, "width": 300, "height": 40}])
    with pytest.raises(ValueError, match="print no line holds"):
        hand.save(REF, [edit(0, "the first", "machine 0")], root, finish=True)
    assert not load_decisions(REF, root) and not (root / "gt/ocr").exists()


def test_an_answer_to_one_line_keeps_the_misprint_waiting_on_another(root):
    hand.save(REF, [edit(1, "teh line", "machine 1", misprint="teh => the")], root)
    hand.save(REF, [edit(0, "the first", "machine 0")], root)
    assert hand.page(REF, root)["lines"][1]["misprint"] == "teh => the"


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_misprint_waits_for_its_page_and_goes_in_as_the_editors(root):
    db.create(root)
    hand.save(REF, [edit(1, "teh line", "machine 1", misprint="teh => the")], root)
    assert not db.read(root, "misprint")
    rep = hand.save(REF, [], root, finish=True)
    assert rep["refused"] == []
    row, = db.read(root, "misprint")
    assert (row["printed"], row["corrected"], row["by"], row["review"]) == (
        "teh", "the", "ed", "ed")
    # Said of a line that is in the text already, it goes in at once.
    hand.save(REF, [edit(2, "adn so", "machine 2", misprint="adn => and")], root)
    assert {r["printed"] for r in db.read(root, "misprint")} == {"teh", "adn"}
    # One that names nothing on its line is reported, and the line is saved.
    rep = hand.save(REF, [edit(0, "first", "machine 0", misprint="xyz => abc")], root)
    assert [r["line"] for r in rep["refused"]] == [0] and words(root)[0] == "first"


@pytest.fixture
def asking(tmp_path):
    """An agent's page with a question of each kind: letters and a misprint on line 2."""
    from harness.tests.test_doubts import second
    _page(tmp_path, flag=None)
    _line_text(tmp_path, 1, "teh plain line")
    _line_text(tmp_path, 2, "a (doubtful) line, adn more", doubt={"doubtful": "or doubtfui"},
               misprint={"adn": "and"})
    second(tmp_path, 2, "doubtful", "doubtfui")
    twice = tmp_path / "review" / REF / SECOND
    said = json.loads((tmp_path / "review" / REF / "proposal.json").read_text())
    said["lines"]["1"] = {"text": "the plain line"}
    twice.write_text(json.dumps(said), encoding="utf-8")
    return tmp_path


def asks(root) -> dict[int, list[tuple]]:
    return {x["index"]: [(q["ask"], q["form"], q["said"]) for q in x["asks"]]
            for x in hand.page(REF, root)["lines"] if x["asks"]}


def test_a_page_carries_its_questions_on_their_lines(asking):
    accept(REF, asking, commit=True)
    lines = {x["index"]: x for x in hand.page(REF, asking)["lines"]}
    assert asks(asking) == {1: [("read twice", "teh", "")],
                            2: [("letters", "doubtful", ""), ("misprint", "adn", "")]}
    # The second reading set in the line, whose own punctuation nobody questioned.
    assert lines[2]["asks"][0]["to"] == "a (doubtfui) line, adn more"
    assert lines[1]["asks"][0]["to"] == "the plain line"
    hand.save(REF, [], asking, finish=True)
    assert asks(asking) == {}, "checked text asks nothing"


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_misprint_answered_is_a_ruling_and_its_line_is_not_the_editors(asking):
    db.create(asking)
    accept(REF, asking, commit=True)
    text = "a (doubtful) line, adn more"
    hand.save(REF, [edit(2, None, text, misprint="adn => and")], asking)
    # What the editor has ruled stays on its line, to be changed or taken away.
    assert asks(asking)[2] == [("letters", "doubtful", ""), ("misprint", "adn", "misprint")]
    assert checked(REF, asking) == frozenset() and not load_decisions(REF, asking)
    # The other answer takes the first one back.
    hand.save(REF, [edit(2, None, text, meant="adn => ")], asking)
    assert not db.read(asking, "misprint")
    assert [(r["form"], r["by"], r["note"]) for r in db.read(asking, "as_printed")] == [
        ("adn", "ed", "the editor, at the scan")]


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_meant_as_printed_waits_for_its_page_like_a_misprint(asking):
    db.create(asking)
    text = "a (doubtful) line, adn more"
    hand.save(REF, [edit(2, text, text)], asking)
    hand.save(REF, [edit(2, None, text, meant="adn => ")], asking)
    assert asks(asking)[2] == [("misprint", "adn", "meant")]
    hand.save(REF, [edit(0, "one", nfd(TEXT[0]))], asking)
    assert asks(asking)[2] == [("misprint", "adn", "meant")], "an answer elsewhere keeps it"
    assert not db.read(asking, "as_printed")
    assert hand.save(REF, [], asking, finish=True)["refused"] == []
    assert [r["form"] for r in db.read(asking, "as_printed")] == ["adn"]


def test_the_pages_still_to_read_leave_out_the_checked_and_what_is_not_text(tmp_path):
    for r in ("1-060", "1-061", "1-062", "1-063"):
        _page(tmp_path, r, flag=None)
    hand.save("1-061", [], tmp_path, finish=True)
    (tmp_path / "gt/zones/_plate.lst").write_text("chukchi-1-062.xml\n", encoding="utf-8")
    assert hand.unchecked(tmp_path) == ["1-060", "1-063"]
    assert hand.after("1-060", [], tmp_path) == "1-063"
    assert hand.after("1-063", [], tmp_path) == "1-060"
    assert hand.after("1-060", ["1-060", "1-061"], tmp_path) == ""


def session(root, *refs, issues=None):
    return Session(refs, root, issues=issues)


def save(s, *edits, ref=REF, **more):
    return s.post("/save", {"ref": ref, "edits": list(edits), **more})


def test_the_page_shows_every_line_beside_its_cut_of_the_scan(root):
    with session(root) as s:
        html = s.get(f"/page/{REF}")
        assert html.count("class=crop") == 3 and "machine 2" in html
        assert "nobody has read" in html


def test_a_line_saves_and_the_page_finishes(root):
    with session(root) as s:
        got = save(s, edit(0, "one", "machine 0"))
        assert words(root)[0] == "one" and got["texts"] == {"0": "one"}
        done = save(s, finish=True)
        assert done["finished"] and done["next"] == ""
        with pytest.raises(HTTPError) as e:
            save(s, edit(0, "two", "machine 0"))
        assert e.value.code == 409 and "changed under this page" in e.value.body


def test_finishing_with_questions_open_says_so_before_it_does(asking):
    accept(REF, asking, commit=True)
    with session(asking) as s:
        said = save(s, finish=True)
        assert "3 questions" in said["ask"] and not said.get("finished")
        assert not checked(REF, asking)
        assert save(s, finish=True, sure=True)["finished"]


def test_a_finished_page_leads_to_the_next_not_yet_checked(tmp_path):
    for r in ("1-060", "1-061", "1-062"):
        _page(tmp_path, r, flag=None)
    with session(tmp_path) as s:
        assert save(s, finish=True)["next"] == "1-061"
        assert "/page/1-061" in s.get("/page/1-062"), "any page of the book is a link away"


def test_the_questions_of_the_book_are_counted_and_each_page_brings_its_own(asking):
    accept(REF, asking, commit=True)
    _page(asking, "1-061", flag=None)
    with session(asking) as s:
        html = s.get("/questions")
        assert f'data-ref="{REF}"' in html and 'data-ref="1-061"' not in html
        assert "adn" not in html, "a page's lines load when they are reached"
        lines = s.get(f"/questions/{REF}")
    assert lines.count("<textarea") == 2, "the lines asked about and no other"
    assert lines.count('data-ask="letters"') == lines.count('data-ask="misprint"') == 1
    assert "doubtfui" in lines and f"/page/{REF}#l-{REF}-2" in lines
    # The lines above and below, to read by.
    assert nfd(TEXT[0]) in lines
    assert lines.count("data-say=unsure") == 3 and lines.count("data-say=misread") == 1


def test_with_nothing_open_the_pages_still_to_check_are_listed(root):
    with session(root) as s:
        html = s.get("/questions")
    assert "Nothing is open" in html and f"/page/{REF}" in html


def test_lines_listed_for_the_editor_show_on_checked_text_until_answered(root):
    hand.save(REF, [], root, finish=True)
    with session(root, issues=[{"ref": REF, "index": 1, "issue": "a second dot?"}]) as s:
        assert "to look at" in s.get("/questions")
        lines = s.get(f"/questions/{REF}")
        assert "a second dot?" in lines and lines.count("<textarea") == 1
        save(s, edit(1, "machine 1", "machine 1"))
        assert 'data-said="own"' in s.get(f"/questions/{REF}")


def test_a_question_shows_how_the_rest_of_the_book_spells_its_forms(asking):
    accept(REF, asking, commit=True)
    s = Session([], asking)
    said = s.get(f"/forms/{REF}/2?form=adn&other=plain")
    assert "adn</b> stands nowhere else" in said
    assert "plain</b> elsewhere in the book:\n1 time, on 1 page" in said
    assert f"/review/page/{REF}#l-{REF}-1" in said and "teh <b>plain</b> line" in said
    assert "<details>" in said and "<details open>" in s.get(
        f"/forms/{REF}/2?form=adn&other=plain&show=true")


def test_a_waiting_line_takes_no_answer_about_a_misprint_before_its_letters(asking):
    """What waits is kept with the line's reading, so the reading would be settled unasked."""
    text = "a (doubtful) line, adn more"
    with pytest.raises(ValueError, match="how the line reads"):
        hand.save(REF, [edit(2, None, text, meant="adn => ")], asking)
    hand.save(REF, [edit(2, text, text, meant="adn => ")], asking)
    assert asks(asking)[2] == [("misprint", "adn", "meant")]


def test_a_misprint_the_editor_found_waits_as_an_answered_question(root):
    hand.save(REF, [edit(1, "teh line", "machine 1", misprint="teh => the")], root)
    q, = hand.page(REF, root)["lines"][1]["asks"]
    assert (q["ask"], q["form"], q["other"], q["said"]) == (
        "misprint", "teh", "the", "misprint")


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
@pytest.mark.parametrize("first", [{}, {"misprint": "adn => and"}, {"meant": "adn => "}])
def test_a_misprint_dismissed_leaves_no_ruling_and_is_not_asked_again(asking, first):
    """The reader's own, or one the editor has said yes or no to."""
    db.create(asking)
    accept(REF, asking, commit=True)
    ids = {x["index"]: x["line_id"] for x in hand.page(REF, asking)["lines"]}
    rows, _ = judgements.rulings(REF, asking, ids)
    for row in rows["misprint"]:
        db.rule(asking, "misprint", row, by="model:test")
    assert db.read(asking, "misprint")
    text = "a (doubtful) line, adn more"
    if first:
        hand.save(REF, [edit(2, None, text, **first)], asking)
    hand.save(REF, [edit(2, None, text, dismiss="adn")], asking)
    assert not db.read(asking, "misprint") and not db.read(asking, "as_printed")
    assert asks(asking)[2] == [("letters", "doubtful", "")]
    assert checked(REF, asking) == frozenset(), "it says nothing of how the line reads"
    # Put into the text again, the page does not bring it back.
    assert not judgements.rulings(REF, asking, ids)[0].get("misprint")


def test_a_misprint_is_dismissed_on_a_page_in_no_text_yet(asking):
    text = "a (doubtful) line, adn more"
    hand.save(REF, [edit(2, None, text, dismiss="adn")], asking)
    assert asks(asking)[2] == [("letters", "doubtful", "")]
    assert not load_decisions(REF, asking), "the line is not the editor's for it"


def test_an_answer_waiting_with_its_line_is_dismissed_and_the_reading_kept(root):
    hand.save(REF, [edit(1, "teh adn", "machine 1", misprint="teh => the | adn => and")], root)
    hand.save(REF, [edit(1, None, "teh adn", dismiss="teh")], root)
    assert asks(root) == {1: [("misprint", "adn", "misprint")]}
    assert words(root)[1] == "teh adn" and load_decisions(REF, root)[1]["text"] == "teh adn"


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_misprint_ruled_on_checked_text_can_be_dismissed_there(root):
    db.create(root)
    hand.save(REF, [edit(1, "teh line", "machine 1", misprint="teh => the")], root, finish=True)
    assert asks(root) == {1: [("misprint", "teh", "misprint")]}
    hand.save(REF, [edit(1, None, "teh line", dismiss="teh")], root)
    assert asks(root) == {} and not db.read(root, "misprint")


def test_dismissing_what_is_not_there_is_refused(root):
    with pytest.raises(ValueError, match="no misprint 'xyz'"):
        hand.save(REF, [edit(1, None, "machine 1", dismiss="xyz")], root)


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_a_misreading_puts_the_line_right_and_leaves_no_misprint(asking):
    """`where the. Yakut`: the full stop was a speck, and dismissing it left it in the text."""
    db.create(asking)
    accept(REF, asking, commit=True)
    text, right = "a (doubtful) line, adn more", "a (doubtful) line, and more"
    hand.save(REF, [edit(2, None, text, dismiss="adn"),
                    edit(2, right, text, note="misreading (speck)")], asking)
    assert words(asking)[2] == right and 2 not in asks(asking)
    assert load_decisions(REF, asking)[2]["note"] == "misreading (speck)"
    assert not db.read(asking, "misprint") and not db.read(asking, "as_printed")


def test_a_question_the_editor_cannot_answer_is_put_aside_and_not_lost(asking):
    accept(REF, asking, commit=True)
    text = "a (doubtful) line, adn more"
    hand.save(REF, [edit(2, None, text, unsure="adn")], asking)
    assert asks(asking)[2] == [("letters", "doubtful", ""), ("misprint", "adn", "unsure")]
    assert hand.questions([REF], asking) == {REF: {"letters": 1, "read twice": 1}}
    assert [q["form"] for q in asked(REF, asking) if q["unsure"]] == ["adn"]
    assert checked(REF, asking) == frozenset(), "it says nothing of how the line reads"
    hand.save(REF, [edit(2, None, text, unsure="doubtful")], asking)
    assert hand.questions([REF], asking) == {REF: {"read twice": 1}}
    with pytest.raises(ValueError, match="nothing is asked about 'xyz'"):
        hand.save(REF, [edit(2, None, text, unsure="xyz")], asking)


JS = Path(__file__).parents[1] / "web/static/js/reading.js"


def node(expr: str):
    src = JS.read_text(encoding="utf-8")
    start = src.index("function part(")
    code = src[start:src.index("// --- end of what is tested alone")]
    return json.loads(subprocess.run(
        ["node", "-e", f"{code}\nconsole.log(JSON.stringify({expr}))"],
        capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("tos,want", [
    ([], "a doubtful line, blaek"),
    (["a doubtfui line, blaek"], "a doubtfui line, blaek"),
    # Two words of one line, each settled on its own.
    (["a doubtfui line, blaek", "a doubtful line, black"], "a doubtfui line, black"),
    # Two readings of one place: the later choice.
    (["a doubtfui line, blaek", "a doubtfuJ line, blaek"], "a doubtfuJ line, blaek"),
])
def test_the_readings_chosen_on_a_line_are_put_together(tos, want):
    assert node(f"compose('a doubtful line, blaek', {json.dumps(tos)})") == want


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("line,form,fix,want", [
    ("where the. Yakut live", "the.", "the", "where the Yakut live"),
    ("the man, the. dog", "the", "a", ""),      # which of them is not said
    ("where the. Yakut", "the.", "", ""),
    ("costs 5", "5", "$& 6", "costs $& 6"),
])
def test_a_misread_word_is_put_right_only_where_there_is_one_to_put_right(line, form, fix, want):
    assert node(f"reread({json.dumps(line)}, {json.dumps(form)}, {json.dumps(fix)})") == want


def test_the_command_says_a_page_has_no_lines_before_it_serves(tmp_path, capsys, monkeypatch):
    from harness.cli import main
    (tmp_path / "project.json").write_text(json.dumps({"stem": "chukchi", "parts": [
        {"n": 1, "pdf": "a"}]}), encoding="utf-8")
    monkeypatch.setattr("harness.web.serve.serve", lambda *a, **k: pytest.fail("served"))
    assert main(["reading", "edit", "1-061", "--root", str(tmp_path)]) == 2
    assert "lines predict" in capsys.readouterr().err


def test_an_answered_line_is_still_the_editors_on_the_page_by_hand(tmp_path):
    _page(tmp_path, flag=None)
    accept(REF, tmp_path, commit=True)
    answer(REF, 2, tmp_path, commit=True)
    assert [x["yours"] for x in hand.page(REF, tmp_path)["lines"]] == [False, False, True]


@pytest.mark.parametrize("named,path,queue", [
    ([], "/questions", []), (["--all"], "/questions", []),
    (["1-060"], "/page/1-060", []),
    (["1-060", "1-061"], "/questions", ["1-060", "1-061"]),
])
def test_one_page_opens_whole_and_anything_else_as_questions(tmp_path, monkeypatch, named,
                                                             path, queue):
    from harness.cli import _reading, main
    for r in ("1-060", "1-061"):
        _page(tmp_path, r, flag=None)
    got = []
    monkeypatch.setattr(_reading, "sit_down", lambda _, a, session, at, *rest:
                        got.append((at, session["queue"])) or 0)
    assert main(["reading", "edit", *named, "--root", str(tmp_path)]) == 0
    assert got == [(path, queue)]


def test_the_old_way_in_says_where_the_screen_went(tmp_path, capsys):
    from harness.cli import main
    assert main(["reading", "doubts", "--browser", "--root", str(tmp_path)]) == 2
    assert "harness reading edit" in capsys.readouterr().err
