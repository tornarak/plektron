"""What a reader records beside a line: each names something the line prints, and none
changes the line."""
from __future__ import annotations

import json
import unicodedata

import pytest
from conftest import JESUP_KEYING

from harness import judgements as jd
from harness.cli import main
from harness.proposal_check import DEFECT, check, fix
from harness.tests.test_names import CHUKCHEE

LINES = ["They sleep in teh tree, near", "Uweˊlen, called", "ra'mkin (peo", "ple); he",
         "went out. The boy", "who had"]


def nfd(s):
    return unicodedata.normalize("NFD", s)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "config").mkdir(exist_ok=True)
    for src in (CHUKCHEE / "config/marks.json", JESUP_KEYING):
        (tmp_path / "config" / src.name).write_text(src.read_text(encoding="utf-8"))
    write(tmp_path, {})
    return tmp_path


def write(root, fields: dict, lines=LINES):
    d = root / "review/1-048"
    d.mkdir(parents=True, exist_ok=True)
    doc = {"ref": "1-048", "lines": {
        str(i): {"text": nfd(t), **fields.get(i, {})} for i, t in enumerate(lines)}}
    (d / "proposal.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2))
    return d / "proposal.json"


def found(root, fields):
    doc = json.loads(write(root, fields).read_text())
    return [(i["line"], i["severity"], i["issue"]) for i in jd.issues(doc["lines"], root)]


def test_a_misprint_names_what_the_line_prints_once(root):
    assert found(root, {0: {"misprint": {"teh": "the"}}}) == []
    [(line, sev, why)] = found(root, {0: {"misprint": {"thw": "thy"}}})
    assert (line, sev) == ("0", DEFECT) and "0 times" in why
    assert "2 times" in found(root, {0: {"misprint": {"ee": "e"}}})[0][2]
    assert found(root, {0: {"misprint": {"teh": "teh"}}})[0][1] == DEFECT


def test_a_line_corrected_in_place_is_caught_by_its_own_misprint(root):
    """The one failure this pass must not have: the line says the correction, not the print."""
    [(_, sev, why)] = found(root, {5: {"misprint": {"woh": "who"}}})
    assert sev == DEFECT and "the line already says" in why


def test_a_word_across_a_line_end_is_whole_on_the_line_it_starts(root):
    lines = ["a long jour-", "nye home"]
    doc = json.loads(write(root, {0: {"misprint": {"journye": "journey"}}}, lines).read_text())
    assert jd.issues(doc["lines"], root) == []


def test_as_printed_says_how_it_is_known(root):
    assert found(root, {0: {"as_printed": {"teh": "Nelson's own spelling, quoted"}}}) == []
    assert "how" in found(root, {0: {"as_printed": {"teh": ""}}})[0][2]
    assert found(root, {0: {"as_printed": {"nope": "x"}}})[0][1] == DEFECT


def test_one_form_is_not_both_a_misprint_and_meant(root):
    got = found(root, {0: {"misprint": {"teh": "the"}, "as_printed": {"teh": "meant"}}})
    assert len(got) == 1 and "both" in got[0][2]


def test_a_swap_is_two_lines_running(root):
    assert found(root, {3: {"swapped": "4"}}) == []
    assert "next line" in found(root, {3: {"swapped": "5"}})[0][2]


def test_a_word_broken_with_no_hyphen_is_spelled_whole(root):
    assert found(root, {2: {"broken": "people"}}) == []
    assert found(root, {2: {"broken": "person"}})[0][1] == DEFECT


def test_what_the_page_says_of_a_word_is_about_a_word_on_the_line(root):
    form = nfd("Uweˊlen")
    assert found(root, {1: {"language": {form: "ckt"}}}) == []
    assert "lists" in found(root, {1: {"language": {form: "tlh"}}})[0][2]
    assert found(root, {4: {"language": {form: "ckt"}}})[0][1] == DEFECT


def test_a_meaning_is_in_the_pages_own_words(root):
    form = "ra'mkin"
    assert found(root, {2: {"meaning": {form: "people"}, "broken": "people"}}) == []
    [(_, sev, why)] = found(root, {2: {"meaning": {form: "tribe"}}})
    assert sev != DEFECT and "page does not print" in why


@pytest.mark.parametrize("value", ["teh", ["teh", "the"], {"teh": 3}])
def test_a_field_of_the_wrong_shape_is_a_defect_not_a_crash(root, value):
    assert found(root, {0: {"misprint": value}})[0][1] == DEFECT


def test_check_carries_them(root):
    p = write(root, {0: {"misprint": {"the": "teh"}}})
    assert any("misprint" in i["issue"] for i in check(p, None, root))


def run(root, *argv):
    return main(["reading", "set", "1-048", *argv, "--root", str(root), "--json"])


def rec(root, n):
    doc = json.loads((root / "review/1-048/proposal.json").read_text())
    return doc["lines"][str(n)]


def test_set_writes_one_or_several_pairs_and_withdraws_them(root, capsys):
    assert run(root, "0", "--field", "misprint", "--value", "teh => the | sleep => slept") == 0
    assert rec(root, 0)["misprint"] == {"teh": "the", "sleep": "slept"}
    assert rec(root, 0)["text"] == LINES[0]
    assert run(root, "0", "--field", "misprint", "--value", "") == 0
    assert "misprint" not in rec(root, 0)
    assert run(root, "0", "--field", "misprint", "--value", "teh the") == 2


def test_the_bulk_form_takes_the_pairs_as_an_object(root, capsys):
    assert run(root, "--field", "misprint", "--values", '{"0": {"teh": "the"}}') == 0
    assert rec(root, 0)["misprint"] == {"teh": "the"}


def test_old_and_new_are_for_a_field_of_text(root, capsys):
    run(root, "0", "--field", "misprint", "--value", "teh => the")
    assert run(root, "0", "--field", "misprint", "--old", "the", "--new", "x") == 2


def test_a_key_written_in_a_pair_becomes_its_form(root):
    """`{?key}` spells a form in the key alphabet, as it does in `text`."""
    p = write(root, {1: {"language": {"{?Uwe'len}": "ckt"}}})
    fix(p, root)
    assert rec(root, 1)["language"] == {nfd("Uweˊlen"): "ckt"}


def test_the_end_of_a_broken_word_is_the_line_befores(root):
    """The text has it on the line that begins it, so a misprint quoting it finds no place."""
    lines = ["he slept хо-", "рошо сго and сго went"]
    doc = json.loads(write(root, {1: {"misprint": {"рошо сго": "рошо его"}}}, lines).read_text())
    [i] = jd.issues(doc["lines"], root)
    assert i["severity"] == DEFECT and "the end of a word" in i["issue"]
    doc = json.loads(write(root, {1: {"misprint": {"сго and": "его and"}}}, lines).read_text())
    assert jd.issues(doc["lines"], root) == []


def test_the_next_line_is_the_one_read_next(root):
    lines = ["the bear came nea-", "He slept.", "rer then."]
    doc = json.loads(write(root, {1: {"swapped": "2"}}, lines).read_text())["lines"]
    assert jd.issues(doc, root) == []
    [i] = jd.issues(doc, root, [0, 2, 1])
    assert "already has 2 before 1" in i["detail"]
    doc = json.loads(write(root, {0: {"misprint": {"nearer": "never"}}}, lines).read_text())["lines"]
    assert jd.issues(doc, root, [0, 2, 1]) == [] and jd.issues(doc, root)


def test_pairs_are_taken_as_the_file_has_them_and_as_the_command_does(root, capsys):
    """46 readers were refused by one and 17 by the other, each for the other's way."""
    pairs = {"teh": "the", "tree": "trees"}
    p = write(root, {0: {"misprint": "teh => the | tree => trees"}})
    assert not [i for i in check(p, None, root) if "misprint" in i["issue"]]
    fix(p, root)
    assert json.loads(p.read_text())["lines"]["0"]["misprint"] == pairs
    from harness.review import load_proposal
    write(root, {0: {"misprint": "teh => the"}})
    assert load_proposal("1-048", root)[0]["misprint"] == {"teh": "the"}
    write(root, {})
    assert main(["reading", "set", "1-048", "0", "--field", "misprint", "--value",
                 json.dumps(pairs), "--root", str(root)]) == 0
    assert json.loads(p.read_text())["lines"]["0"]["misprint"] == pairs
    assert jd.parse("{ke'let} => a spirit") == {"{ke'let}": "a spirit"}
    assert "not a set of pairs" in found(root, {0: {"misprint": "teh"}})[0][2]
