"""`reading settle`: a cheap reader's page beside the draft it started from, and a third reader of
each place they differ. The draft is given here and the strips are not cut: what is asked, and what
is made of the answers."""
from __future__ import annotations

import json
import unicodedata

import pytest
from conftest import write_project

from harness import settle as S
from harness import strips

A, B = "1-002", "1-003"
M = "model:claude-sonnet-5-6"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


@pytest.fixture
def book(tmp_path, monkeypatch):
    write_project(tmp_path)
    drafts: dict[str, dict[int, str]] = {}
    monkeypatch.setattr(S, "_drafted", lambda ref, root: drafts.get(ref, {}))

    def page(ref, *lines, **more):
        """Each line as `(draft, reading)`."""
        drafts[ref] = {i: nfd(d) for i, (d, _) in enumerate(lines)}
        p = tmp_path / "review" / ref / "proposal.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"lines": {
            str(i): {"text": nfd(t), **more.get(f"l{i}", {})} for i, (_, t) in enumerate(lines)}}))
        return p
    return tmp_path, page


def line(root, i, ref=A) -> dict:
    return json.loads((root / "review" / ref / "proposal.json").read_text())["lines"][str(i)]


def answer(root, said: dict[str, str], ref=A) -> None:
    for w in strips.kept(ref, root):
        if w["form"] in said:
            strips.record(ref, root, w["place"], said[w["form"]], M)


def test_what_differs_is_asked_and_what_a_rule_settles_is_not(book):
    root, page = book
    page(A, ("The tribc came down", "The tribe came down"),
         ('He said "come" here', "He said “come” here"),
         ("pages 12–14 of it", "pages 12-14 of it"),
         ("the same here", "the same here"))
    assert S.marks([A], root, commit=True) == [{"ref": A, "differ": 1, "native": 0, "doubts": 0}]
    assert line(root, 0)["doubt"] == {"tribe": S.DIFFER}
    assert all("doubt" not in line(root, i) for i in (1, 2, 3))


def test_asking_reports_and_writes_nothing_without_commit(book):
    root, page = book
    p = page(A, ("tribc", "tribe"))
    was = p.read_text()
    assert S.marks([A], root)[0]["differ"] == 1 and p.read_text() == was


def test_asked_again_it_asks_nothing_twice(book):
    root, page = book
    page(A, ("The tribc came", "The tribe came"))
    S.marks([A], root, commit=True)
    assert S.marks([A], root, commit=True)[0]["differ"] == 0


def test_a_word_printed_twice_is_asked_with_its_neighbour(book):
    root, page = book
    page(A, ("the man and tbe dog", "the man and the dog"))
    S.marks([A], root, commit=True)
    assert line(root, 0)["doubt"] == {"and the": S.DIFFER}


@pytest.mark.parametrize("saw,text,how", [
    ("tribe", "The tribe came down", "reading"), ("tribc", "The tribc came down", "draft"),
    ("trihe", "The tribe came down", "neither"), (None, "The tribe came down", "unread")])
def test_two_of_three_decide(book, saw, text, how):
    root, page = book
    page(A, ("The tribc came down", "The tribe came down"))
    S.marks([A], root, commit=True)
    if saw:
        answer(root, {"tribe": saw})
    n, left = S.take([A], root, commit=True)
    assert n == {how: 1} and line(root, 0)["text"] == text
    assert [x["why"] for x in left] == ([how] if how in ("neither", "unread") else [])
    # What nobody has settled stays a doubt, for whoever looks at the scan.
    assert ("doubt" in line(root, 0)) is bool(left)


def test_one_letter_may_be_the_readings_and_the_next_the_drafts():
    assert S.two_of_three("abcd", ["abcx"], ["ybcd"]) == ["abcd"]
    assert S.two_of_three("abzd", ["abcx"], ["ybcd"]) is None


def test_a_settled_word_takes_its_lists_with_it(book):
    root, page = book
    page(A, ("he saw Qamāˊits there", "he saw Qamaˊits there"),
         l0={"native": nfd("Qamaˊits"), "resolved": "ˊ = U+02CA",
             "meaning": {nfd("Qamaˊits"): "a deity"}})
    S.marks([A], root, commit=True)
    answer(root, {nfd("Qamaˊits"): nfd("Qamāˊits")})
    S.take([A], root, commit=True)
    got = line(root, 0)
    assert got["text"] == nfd("he saw Qamāˊits there") and got["native"] == nfd("Qamāˊits")
    assert got["meaning"] == {nfd("Qamāˊits"): "a deity"} and "doubt" not in got
    assert got["resolved"] == nfd("ā = a+U+0304 | ˊ = U+02CA")


def test_a_native_word_both_have_alike_is_asked_as_well(book):
    """One started from the other, so their agreeing says little."""
    root, page = book
    page(A, ("he saw Qamaˊits there", "he saw Qamaˊits there"))
    assert S.marks([A], root, commit=True)[0]["native"] == 1
    answer(root, {nfd("Qamaˊits"): nfd("Qamāˊits")})
    n, left = S.take([A], root, commit=True)
    assert n == {"native, otherwise": 1} and left[0]["blind"] == nfd("Qamāˊits")
    # Two readings against one is not two of three: it waits for somebody to look.
    assert line(root, 0)["text"] == nfd("he saw Qamaˊits there")
    assert line(root, 0)["doubt"] == {nfd("Qamaˊits"): S.ONCE}


def test_a_native_word_read_the_same_is_settled(book):
    root, page = book
    page(A, ("he saw “Qamaˊits,” there", "he saw “Qamaˊits,” there"))
    S.marks([A], root, commit=True)
    answer(root, {nfd("“Qamaˊits,”"): nfd("Qamaˊits")})
    assert S.take([A], root, commit=True) == ({"native, the same": 1}, [])
    assert "doubt" not in line(root, 0)


def test_a_word_on_four_lines_is_asked_about_once_and_not_passed_over(book):
    root, page = book
    page(A, *[("the Qamaˊits say", "the Qamaˊits say")] * 2)
    page(B, *[("the Qamaˊits say", "the Qamaˊits say")] * 2)
    assert [r["native"] for r in S.marks([A, B], root, commit=True)] == [1, 0]


def test_the_readers_own_doubt_is_asked_and_never_cleared(book):
    root, page = book
    page(A, ("a worn word here", "a worn word here"), l0={"doubt": {"worn": "the o is broken"}})
    assert S.marks([A], root, commit=True) == [{"ref": A, "differ": 0, "native": 0, "doubts": 1}]
    answer(root, {"worn": "worn"})
    S.take([A], root, commit=True)
    assert line(root, 0)["doubt"] == {"worn": "the o is broken"}


def test_small_capitals_are_keyed_as_capitals():
    assert S.ruled(["XIV"], ["XɪV"]) and S.ruled(["NOTE"], ["NOTE"])
    assert not S.ruled(["tribe"], ["tribc"])
