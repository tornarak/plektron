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


def test_a_word_asked_where_it_first_stands_is_asked_nowhere_else_the_next_time(book):
    root, page = book
    page(A, *[("the Qamaˊits say", "the Qamaˊits say")] * 5)
    assert S.marks([A], root, commit=True)[0]["native"] == 1
    assert S.marks([A], root, commit=True)[0]["native"] == 0


def test_of_a_running_head_only_the_number_is_asked(book, monkeypatch):
    root, page = book
    monkeypatch.setattr(S, "heads", lambda ref, root: {0, 1})
    page(A, ("SMITH, ARCHEOLOGY OF LYTTON", "SMITH, ARCHEOLOGV OF LYTTON"), ("145", "146"),
         ("the geology of it", "the gcology of it"))
    S.marks([A], root, commit=True)
    assert "doubt" not in line(root, 0)
    assert line(root, 1)["doubt"] == {"146": S.DIFFER}
    assert line(root, 2)["doubt"] == {"gcology": S.DIFFER}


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


def test_a_misprint_that_was_the_readers_slip_is_none(book):
    root, page = book
    page(A, ("Mr. Teit says", "Mr Teit says"), l0={"misprint": {"Mr": "Mr."}})
    S.marks([A], root, commit=True)
    answer(root, {"Mr": "Mr."})
    S.take([A], root, commit=True)
    assert line(root, 0)["text"] == "Mr. Teit says" and "misprint" not in line(root, 0)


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


def test_a_museum_number_is_settled_as_any_word_is(book):
    """Its digits go in where two of three saw them; one reader's alone wait for a look."""
    root, page = book
    page(A, ("18/2804 Grave", "16/2804 Grave"), ("nothing like it", "??/???? like it"))
    S.marks([A], root, commit=True)
    answer(root, {"16/2804": "16/2804", "??/????": "99/2612"})
    _, left = S.take([A], root, commit=True)
    assert line(root, 0)["text"] == "16/2804 Grave"
    assert line(root, 1)["text"] == "??/???? like it" and left[0]["blind"] == "99/2612"


def test_what_a_rule_settles_since_it_was_asked_is_cleared(book):
    root, page = book
    page(A, ("pages 12–14", "pages 12-14"), l0={"doubt": {"12-14": S.DIFFER}})
    assert S.take([A], root, commit=True) == ({}, []) and "doubt" not in line(root, 0)


def test_the_curled_mark_is_one_mark_however_the_draft_writes_it():
    """Both saw a curl; a stroke, or a mark left out, is another thing."""
    assert S.ruled([nfd("Skʼaˊg˙nas")], [nfd("Sk’aˊg˙nas")])
    assert S.ruled([nfd("G˙itʼinaˊ.)")], [nfd("G˙it’inaˊ.)")])
    assert S.ruled([nfd("K˙ʼiūˊstʼa")], [nfd("K˙’iūˊst’a")])
    assert not S.ruled([nfd("Skʼaˊg")], [nfd("Skˊaˊg")])
    assert not S.ruled([nfd("Skʼaˊg")], [nfd("Skaˊg")])
    assert not S.ruled([nfd("Skʼāˊg")], [nfd("Sk’aˊg")])


def test_a_ligature_the_recognizer_has_not_is_not_asked():
    assert S.ruled(["ARCHÆOLOGY"], ["ARCHEOLOGY"]) and S.ruled(["vertebræ"], ["vertebrae"])
    assert not S.ruled(["ARCHÆOLOGY"], ["ARCHEOLOGV"])
    assert not S.ruled(["ARCHEOLOGY"], ["ARCHÆOLOGY"])


def test_small_capitals_are_keyed_as_capitals():
    assert S.ruled(["XIV"], ["XɪV"]) and S.ruled(["NOTE"], ["NOTE"])
    assert not S.ruled(["tribe"], ["tribc"])


def test_readers_are_filled_and_none_has_a_page_twice():
    pages = [("1-002", [0] * 2, []), ("1-003", [0] * 25, []), ("1-003", [0] * 8, []),
             ("1-004", [0] * 10, []), ("1-005", [0] * 5, []), ("1-005", [0] * 1, [])]
    got = S.packed(pages)
    assert len(got) == 3 and sum(len(b) for b in got) == len(pages)
    assert all(sum(len(x[1]) for x in b) <= strips.A_READER for b in got)
    assert all(len({x[0] for x in b}) == len(b) for b in got)


def test_what_was_seen_on_the_scan_goes_in_by_one_table_or_not_at_all(book):
    root, page = book
    page(A, ("he saw Qamaˊits there", "he saw Qamaʼits there"), ("the hairs, or", "the hairs or"))
    S.marks([A], root, commit=True)
    table = f"# seen\n| {A} 0 | Qamaʼits | Qamāˊits |\n{A} 1 | hairs or |\n"
    with pytest.raises(ValueError, match="stands 0 times"):
        S.seen(table + f"{A} 1 | no such word | x\n", root, commit=True)
    assert line(root, 0)["text"] == nfd("he saw Qamaʼits there")
    S.seen(table, root, commit=True)
    assert line(root, 0)["text"] == nfd("he saw Qamāˊits there") and "doubt" not in line(root, 0)
    assert line(root, 1)["text"] == "the hairs or" and "doubt" not in line(root, 1)


def test_a_heading_in_capitals_names_its_plain_capitals_too(book):
    """`reading check` asks for an `E` inside a word, which may be the notation's small one."""
    from harness.keying import rules
    from harness.proposal_check import _notation_codepoints, _stated_codepoints
    root, _ = book
    rec = {"text": nfd("TRADITION OF NUSĒˊÊX."), "resolved": "x"}
    S.follow(rec, [("a", "b")], root)
    assert set(_notation_codepoints(rec["text"], rules(root))) <= _stated_codepoints(rec["resolved"])


def test_answers_that_come_at_once_all_stand(book):
    """An agent sends its 25 in one go, each a program of its own."""
    from concurrent.futures import ThreadPoolExecutor

    from harness import strips
    root, page = book
    words = [f"w{i:02d}a" for i in range(24)]
    page(A, (" ".join(words), " ".join(w[:-1] + "e" for w in words)))
    S.marks([A], root, commit=True)
    places = [w["place"] for w in strips.kept(A, root)]
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda at: strips.record(A, root, at, "seen", "model:b"), places))
    assert {f"0@{k}" for k in line(root, 0)["second"]} == set(places)


@pytest.mark.parametrize("mine,theirs,saw,now", [
    ("7 1/2", "7]", "the 7½ of", "7 1/2"),
    ("16/2501-16/2511.", "2481-245r.", "16/2501—16/2511.", "16/2501-16/2511."),
    ("SNĒNĒʼÎQ.", "SNENEˊlO.", "Snēnēˊîq.", "SNĒNĒˊÎQ."),
    ("Tʼōtqoaʼya.", "Tˊōtqoaˊya.", "T’ōtqoaˊya.", "Tʼōtqoaˊya.")])
def test_what_was_seen_is_read_by_the_rules_of_the_keying(book, mine, theirs, saw, now):
    """A blind reader is told none, and writes the picture."""
    root, page = book
    page(A, (f"the {theirs} of it", f"the {mine} of it"))
    S.marks([A], root, commit=True)
    answer(root, {w["form"]: saw for w in strips.kept(A, root)})
    assert S.take([A], root, commit=True)[1] == []
    assert line(root, 0)["text"] == nfd(f"the {now} of it")


def test_what_a_reader_typed_goes_with_the_line_it_made(book):
    root, page = book
    page(A, ("he saw Qamaˊits", "he saw Qamaʼits"), l0={"as_typed": "he saw {Qama_a1its}"})
    S.marks([A], root, commit=True)
    S.seen(f"{A} 0 | Qamaʼits | Qamaˊits", root, commit=True)
    assert "as_typed" not in line(root, 0)


@pytest.mark.parametrize("had,now", [
    ("Fig. 5.—Bear’s ear", "Fig. 5. — Bear’s ear"), ("Fig. 13. —Arm of it", "Fig. 13. — Arm of it"),
    ("are as follows:—", "are as follows: —"), ("their home,—the coast", "their home,—the coast"),
    ("8—MEM. AM. MUS.", "8—MEM. AM. MUS."), ("home.”—“Do you", "home.”—“Do you")])
def test_a_dash_after_a_stop_is_spaced_by_the_rule_and_no_other(book, had, now):
    root, page = book
    page(A, (had, had))
    S.take([A], root, commit=True)
    assert line(root, 0)["text"] == now


def test_how_such_a_dash_is_spaced_is_not_asked():
    assert S.ruled(["13.", "—Arm"], ["13.", "—", "Arm"])
    assert not S.ruled(["home,—the"], ["home,", "—", "the"])


def test_a_figure_the_reader_dropped_is_left_to_a_look(book):
    root, page = book
    page(A, ("1895.", "1895"))
    S.marks([A], root, commit=True)
    answer(root, {"1895": "1895 4"})
    _, left = S.take([A], root, commit=True)
    assert left[0]["blind"] == "1895 4" and "doubt" in line(root, 0)
    assert not S.more("than Qamaˊits, his", "stronger than Qamāʼits, his foe")
