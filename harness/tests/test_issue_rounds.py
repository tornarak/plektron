"""Rounds of agents over the finished edition (`harness/issue_rounds.py`): lists over the whole
book, then pages read as a reader sees them, all of it filed as issues."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from harness import issue_rounds as R
from harness import issues as I
from harness import proof_page, strips
from harness import rulings_db as db
from harness.cli import main
from harness.entities import load as entries
from harness.entities import occurrences
from harness.generate import generate
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_issues import M, book, filed, page  # noqa: F401
from harness.tests.test_lexicon_tokens import nfd

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")

C = "model:c"


@pytest.fixture(autouse=True)
def here(tmp_path, monkeypatch):
    """What an agent reads and writes is under the repository's own `scratch/`: here, a
    folder of the test's."""
    monkeypatch.setattr(R, "FILES", tmp_path / "scratch" / "issues")


@pytest.fixture
def linked(book):  # noqa: F811
    """The page with its place linked: the entry spells it as the page does."""
    entry(book, "place:uwelen", review="ed", aliases=[(nfd("Uweˊlen"), True)])
    generate("1-021", book)
    return book


def cli(root: Path, *argv: str) -> int:
    return main(["issue", *argv, "--root", str(root)])


def said(capsys, root: Path, *argv: str) -> dict:
    capsys.readouterr()
    code = main(["issue", *argv, "--json", "--root", str(root)])
    return {"code": code, "out": json.loads(capsys.readouterr().out or "null")}


def queued(root: Path, what: str, id_: str = "r1", *refs: str) -> list[dict]:
    assert cli(root, "queue", id_, what, *(refs or ("--all",)), "--by", M, "--commit") == 0
    return R.load(root, id_)["batches"]


def given(root: Path, id_: str = "r1") -> tuple[dict, str]:
    b = R.claim(root, id_)
    return b, Path(b["read"]).read_text(encoding="utf-8")


# --- a link and its line --------------------------------------------------------------------

def test_a_link_is_listed_with_the_words_either_side_of_it(linked):
    got = occurrences(["place:uwelen"], ["1-021"], entries(linked), linked)["place:uwelen"]
    row, = got["linked"]
    assert row["text"] == nfd("Uweˊlen")
    assert row["before"] == "They came to"
    assert row["after"].startswith("in the spring, and teh spi")


def test_a_corrected_misprint_beside_a_link_is_said_once(linked):
    filed(linked, "teh", "a slip", M, reads="the", kind="misprint")
    I.accept(linked, 1, M)
    got = occurrences(["place:uwelen"], ["1-021"], entries(linked), linked)["place:uwelen"]
    assert "and the spi" in got["linked"][0]["after"]


# --- pages ----------------------------------------------------------------------------------

def test_a_page_is_given_as_a_reader_sees_it_with_what_is_already_said_of_it(linked):
    filed(linked, "barked again", "is this right?", "ed")
    filed(linked, "in the spring", "a wrong season", M)
    I.settle(linked, 2, "dismissed", "ed", "it is meant")
    queued(linked, "pages")
    b, text = given(linked)
    assert (b["batch"], b["agent"]) == ("pages-01", "proofreader")
    assert "## 1-021" in text and "chukchi-1-021.png" in text
    assert "](place:uwelen)" in text                    # a link says where it leads
    assert "spirits went there" in text                 # a word the line broke is whole
    assert "#1" in text and "is this right?" in text and "the editor's" in text
    assert "#2" in text and "it is meant" in text
    assert "The editor's own, #1, is open" in text
    assert R.claim(linked, "r1") is None


def test_no_issue_of_the_editor_s_is_looked_for_where_there_is_none(linked):
    filed(linked, "in the spring", "a wrong season", M)
    queued(linked, "pages")
    assert "the editor has no open issue here" in given(linked)[1]


def test_a_misprint_is_shown_corrected_with_the_print_beside_it(book):  # noqa: F811
    filed(book, "teh", "a slip", M, reads="the", kind="misprint")
    I.accept(book, 1, M)
    queued(book, "pages")
    assert "the ⟦print: teh⟧" in given(book)[1]


def test_a_native_word_with_no_mark_is_shown_as_one(book):  # noqa: F811
    p = book / "tei" / "chukchi-1-021.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="9"/>'
                 '<p>The stem <foreign xml:lang="ckt" resp="#ed">vel</foreign>, and '
                 '<foreign xml:lang="ru" resp="#ed">ostavka</foreign> in Russian.</p>'
                 '</body></text></TEI>', encoding="utf-8")
    assert proof_page.blocks("1-021", book) == ["The stem {vel}, and ostavka in Russian."]


def test_no_text_of_a_page_is_left_out_whatever_holds_it(book):  # noqa: F811
    p = book / "tei" / "chukchi-1-021.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="9"/><ab>'
                 '<note n="3"><label>3.</label> of a kind apart</note></ab>'
                 '<p part="I">beside <quote>a quotation</quote> it</p>'
                 '<table><row><cell>one</cell><cell>two</cell></row></table><sp><speaker>He'
                 '</speaker><p>says</p></sp></body></text></TEI>', encoding="utf-8")
    assert proof_page.blocks("1-021", book) == [
        "note 3: **3.** of a kind apart", "beside a quotation it (goes on over the page)",
        "| one | two |", "He", "says"]


def test_what_a_page_shows_without_words_is_said(book):  # noqa: F811
    (book / "edition").mkdir(exist_ok=True)
    (book / "edition" / "toc.json").write_text(
        '{"entries": [{"id": "chI.1", "title": "The Dog"}]}', encoding="utf-8")
    p = book / "tei" / "chukchi-1-021.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="9"/>'
                 '<list><item xml:id="item-1-021-1">a lead</item><item>a team</item>'
                 '<item next="#item-1-022-1">a sledge</item></list>'
                 '<milestone unit="section" n="chI.1"/><milestone unit="section" n="gone"/>'
                 '<figure/><figure n="2"><figDesc>Fig. 2. A dog.</figDesc></figure>'
                 '<p>It barks.</p></body></text></TEI>', encoding="utf-8")
    assert proof_page.blocks("1-021", book) == [
        "(goes on from the page before) - a lead", "- a team",
        "- a sledge (goes on over the page)", "(here begins: The Dog)",
        "(a picture, no caption)", "caption: Fig. 2. A dog.", "It barks."]


def test_a_reader_of_pages_is_given_every_entry_there_is(linked):
    queued(linked, "pages")
    at = R.FILES.absolute() / "r1-entries.md"
    assert f"Every entry there is: {at}" in given(linked)[1]
    assert "place: " in at.read_text() and "uwelen" in at.read_text()


def test_batches_are_cut_where_a_section_opens(book, monkeypatch):  # noqa: F811
    for ref in ("1-022", "1-023", "1-024", "1-026"):
        stores(book, ref, [("MainZone-P", lines_at([f"Page {ref} says this."]))])
        generate(ref, book)
    monkeypatch.setattr(R, "PAGES", 2)
    monkeypatch.setattr(R, "openings", lambda root: {"1-024"})
    got = R.cut(book, "r1", "pages", R.pages(book), M)["batches"]
    # Three pages, since none but 1-024 opens a section; and 1-026 does not follow 1-024.
    assert [b["asks"] for b in got] == [["1-021", "1-022", "1-023"], ["1-024"], ["1-026"]]


def test_a_leaf_with_no_page_is_said_and_left_out(book, capsys):  # noqa: F811
    batch, = queued(book, "pages", "r1", "1-021", "1-099")
    assert batch["asks"] == ["1-021"] and "1-099" in capsys.readouterr().err


def test_a_batch_has_the_ends_of_the_pages_either_side_for_the_sense(book):  # noqa: F811
    for ref in ("1-022", "1-023"):
        stores(book, ref, [("MainZone-P", lines_at([f"Page {ref} says this."]))])
        generate(ref, book)
    queued(book, "pages", "r1", "1-022")
    text = given(book)[1]
    assert "heard it. The dog barked again at the man." in text and "Page 1-023" in text
    assert text.count("for the sense") == 2


def test_a_batch_is_taken_once_comes_back_and_the_round_is_finished_when_all_is_settled(
        book, capsys):  # noqa: F811
    queued(book, "pages")
    b, _ = given(book)
    assert cli(book, "queue", "r1", "pages", "--all", "--by", M, "--commit") != 0
    assert cli(book, "new", "1-021", "--words", "barked again", "--says", "twice?", "--by", M,
               "--round", "r1/pages-01", "--commit") == 0
    got = said(capsys, book, "reconcile", "r1")
    assert got["code"] == 1
    row, = got["out"]["batches"]
    assert (row["state"], row["filed"], row["open"]) == ("out", 1, 1)
    assert cli(book, "done", "r1/pages-01", "--commit") == 0
    assert said(capsys, book, "reconcile", "r1")["code"] == 1       # nobody has settled it
    I.settle(book, 1, "dismissed", C, "it barks twice")
    got = said(capsys, book, "reconcile", "r1")
    assert got["code"] == 0 and got["out"]["batches"][0]["state"] == "back"


def test_a_batch_nobody_brought_back_is_offered_again(book):  # noqa: F811
    queued(book, "pages")
    given(book)
    assert cli(book, "reconcile", "r1", "--release", "--commit") == 1
    assert R.claim(book, "r1") is not None


def test_an_issue_names_a_batch_that_is_there(book, capsys):  # noqa: F811
    queued(book, "pages")
    assert cli(book, "new", "1-021", "--words", "barked again", "--says", "twice?", "--by", M,
               "--round", "r1/pages-07", "--commit") != 0
    assert I.load(book) == []


# --- spelling -------------------------------------------------------------------------------

WORDS = ["qwick", "zorbled", "Smitth"]


@pytest.fixture
def odd(book, monkeypatch):  # noqa: F811
    stores(book, "1-022", [("MainZone-P", lines_at(
        ["The qwick man zorbled past Mr. Smitth at noon."]))])
    generate("1-022", book)
    monkeypatch.setattr(R.Q, "ask", lambda root, refs, kinds, tick=None: {
        "spelling": [{"row": f"/{w}", "ref": "1-022", "token": w, "count": 1,
                      "first_seen": "1-022"} for w in WORDS]})
    monkeypatch.setattr(R, "two_ways", lambda root: [])
    return book


def good(b: dict, *lines: str) -> None:
    Path(b["write"]).write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_a_spelling_is_given_with_its_line(odd):
    queued(odd, "spelling")
    b, text = given(odd)
    assert b["agent"] == "list-reader"
    assert "- `qwick`" in text and "1-022: The **qwick** man zorbled" in text


def test_every_spelling_is_answered_before_a_batch_comes_back(odd, capsys):
    queued(odd, "spelling")
    b, _ = given(odd)
    good(b, "zorbled | a verb of the book's own")
    I.file(odd, "words", "1-022", "for quick", M, quote="qwick man", reads="quick man",
           kind="misprint", round_="r1/spelling-01")
    assert cli(odd, "done", "r1/spelling-01", "--commit") != 0
    assert "Smitth" in capsys.readouterr().err
    assert db.stored(odd, "as_printed") == []           # all of it or none
    good(b, "zorbled | a verb of the book's own", "Smitth")
    assert cli(odd, "done", "r1/spelling-01", "--commit") == 0
    rows = {r["form"]: r for r in db.stored(odd, "as_printed")}
    assert {*rows} == {"zorbled", "Smitth"}
    assert rows["zorbled"]["note"] == "a verb of the book's own"
    assert (rows["Smitth"]["by"], rows["Smitth"]["review"], rows["Smitth"]["line"]) == (
        M, "mz", "")
    assert len(db.in_round(odd, "r1")["as_printed"]) == 2


@pytest.mark.parametrize("line,why", [("quick", "was not asked"),
                                      ("qwick", "both good and wrong")])
def test_a_word_not_asked_about_or_answered_twice_is_refused(odd, capsys, line, why):
    queued(odd, "spelling")
    b, _ = given(odd)
    I.file(odd, "words", "1-022", "for quick", M, quote="qwick man", kind="misprint",
           round_="r1/spelling-01")
    good(b, "zorbled", "Smitth", line)
    assert cli(odd, "done", "r1/spelling-01", "--commit") != 0
    assert why in capsys.readouterr().err


def test_a_word_the_book_has_two_ways_is_never_called_good(odd, capsys, monkeypatch):
    monkeypatch.setattr(R, "two_ways", lambda root: [
        {"forms": ["Kuku-pin", "Kuku-pɪn"], "at": {"Kuku-pin": ["1-022"], "Kuku-pɪn": []}}])
    queued(odd, "spelling")
    b, text = given(odd)
    assert "`Kuku-pin`" in text and "two ways" in text
    good(b, *WORDS, "Kuku-pin")
    assert cli(odd, "done", "r1/spelling-01", "--commit") != 0
    assert "only the scan can say" in capsys.readouterr().err


def test_a_word_is_asked_about_while_two_spellings_of_it_are_not_ruled_on(monkeypatch):
    """Once the odd one is ruled the book's own, the other is the word and no question."""
    def row(form, exempt):
        return {"fold": "kukupin", "form": form, "ref": "1-022", "exempt": exempt}
    rows = [row("Kuku-pin", False), row("Kuku-pɪn", False), row("kuku-pɪn", False)]
    monkeypatch.setattr("harness.marks.gt_conflicts", lambda root: {"conflict": rows})
    assert [t["forms"] for t in R.two_ways(Path("."))] == [["Kuku-pin", "Kuku-pɪn", "kuku-pɪn"]]
    rows[0]["exempt"] = True
    assert R.two_ways(Path(".")) == []


# --- links and pictures ---------------------------------------------------------------------

def test_links_are_dealt_by_entry_each_with_its_line(linked):
    batch, = queued(linked, "links")
    assert batch["asks"] == ["place:uwelen"]
    text = given(linked)[1]
    assert "## place:uwelen" in text and "a gloss" in text
    assert "- 1-021: They came to **" in text


def test_an_entry_with_many_links_is_split(linked, monkeypatch):
    monkeypatch.setattr(R, "CHARS", 1)
    entry(linked, "taxon:dog", review="ed", aliases=[("dog", True)])
    generate("1-021", linked)
    got = queued(linked, "links")
    assert [b["asks"] for b in got] == [["place:uwelen"], ["taxon:dog"], ["taxon:dog"]]
    assert sum(len(b["links"]) for b in got) == 3


def test_pictures_are_set_on_sheets_beside_their_captions(book, monkeypatch, tmp_path):  # noqa: F811
    from PIL import Image
    for k in ("001", "002"):
        Image.new("L", (300, 200), 128).save(tmp_path / f"{k}.png")
    monkeypatch.setattr(R, "pictures", lambda root, refs: [
        {"on": f"1-021/{k}", "n": n, "caption": c, "path": str(tmp_path / f"{k}.png")}
        for k, n, c in (("001", "4", "Fig. 4. A lamp."), ("002", "", ""))])
    batch, = queued(book, "pictures")
    assert batch["asks"] == ["1-021/001", "1-021/002"]
    b, text = given(book)
    sheet, = b["look"]
    assert Path(sheet).exists() and sheet in text
    assert "- 1-021/001: Fig. 4. A lamp." in text and "- 1-021/002: no caption" in text


# --- the lexicon ----------------------------------------------------------------------------

@pytest.fixture
def worded(book):  # noqa: F811
    """Two villages said alike, a note, a word that says nothing, and a Russian one."""
    def row(form, description="", gloss="", remark="", note=""):
        return {"form": nfd(form), "description": description, "gloss": gloss, "remark": remark,
                "note": note}
    db.write(book, {"language": [{"form": nfd(f), "lang": lang} for f, lang in (
        ("Uweˊlen", "ckt"), ("keˊlet", "ckt"), ("Veˊrkan", "ckt"), ("Ñaˊu", "ckt"),
        ("Hälfte", "none"))]}, M)
    got = db.write(book, {"dictionary": [
        row("Uweˊlen", "a village"), row("keˊlet", 'the "spirits"', "ghosts", "A longer note."),
        row("Veˊrkan", "a village"), row("Ñaˊu", note="a bare list"), row("Hälfte", "half")]}, M)
    assert not got["errors"], got
    return book


def test_the_lexicon_is_dealt_with_what_is_said_alike_together(worded):
    batch, = queued(worded, "lexicon")
    assert batch["agent"] == "list-reader"
    assert batch["asks"] == [nfd(f) for f in ("Uweˊlen", "Veˊrkan", "keˊlet")]
    text = given(worded)[1]
    assert "- `{Uwe'len}` a village\n- `{Ve'rkan}` a village\n" in text
    assert "- `{ke'let}` “ghosts” — the “spirits”\n  - note: A longer note.\n" in text


def test_a_long_lexicon_is_cut(worded, monkeypatch):
    monkeypatch.setattr(R, "CHARS", 1)
    assert [len(b["asks"]) for b in queued(worded, "lexicon")] == [1, 1, 1]


def test_an_issue_is_filed_on_a_word_by_its_key(worded, capsys):
    queued(worded, "lexicon")
    file = ("--kind", "card", "--says", "of where", "--by", M, "--round", "r1/lexicon-01",
            "--commit")
    assert cli(worded, "new", "{Uwe'len}", *file) == 0
    x, = I.load(worded)
    assert (x["on"], x["target"], x["round"]) == ("word", nfd("Uweˊlen"), "r1/lexicon-01")
    capsys.readouterr()
    assert cli(worded, "new", "{Uwe'len} {Uwe'len}", *file) == 2
    assert "no such word in the lexicon" in capsys.readouterr().err
    got = said(capsys, worded, "review", "--by", C)["out"]["issues"]
    assert [r["settles"] for r in got] == ["you"]


def test_a_russian_phrase_of_the_lexicon_is_named_as_the_list_has_it(worded):
    """No page need print it so: `товарищъ скуки` stands in another case on every one."""
    said_so = nfd("товарищъ скуки")
    got = db.write(worded, {"language": [{"form": said_so, "lang": "ckt"}],
                            "dictionary": [{"form": said_so, "description": "a companion"}]}, M)
    assert not got["errors"], got
    assert cli(worded, "new", "{товарищъ скуки}", "--kind", "card", "--says", "whose?", "--by",
               M, "--commit") == 0
    assert I.load(worded)[0]["target"] == said_so


def test_a_word_the_editor_approved_is_the_editors_to_settle(worded, capsys):
    db.write(worded, {"dictionary": [{"form": nfd("Uweˊlen"), "description": "a cape"}]}, "ed",
             change=True)
    I.file(worded, "word", nfd("Uweˊlen"), "a village", M, kind="card")
    got = said(capsys, worded, "review", "--by", C)["out"]["issues"]
    assert [r["settles"] for r in got] == ["the editor"]


# --- the dictionaries -----------------------------------------------------------------------

@pytest.fixture
def doubted(book, monkeypatch):  # noqa: F811
    """A page's word that a dictionary has with another letter."""
    from harness import dictionaries as D
    form = nfd("Uweˊlen")
    monkeypatch.setattr(D, "differing", lambda root: [(form, D.Witness("differs", True, (
        D.Entry("1937", "uwélen", "(сущ.) деревня", "(n.) a village"),), "l", "r"))])
    return book, form


def test_a_word_a_dictionary_has_otherwise_is_given_with_its_line(doubted):
    root, form = doubted
    batch, = queued(root, "dictionaries")
    assert (batch["agent"], batch["asks"]) == ("list-reader", [form])
    b, text = given(root)
    assert "`{Uwe'len}`: l here, r there" in text
    assert "a village" in text
    assert re.search(r"- 1-021 0@\d+: They came to \*\*", text) and "write" in b


def test_a_word_the_scan_shows_so_is_printed_so_and_not_asked_about_again(doubted, capsys):
    root, form = doubted
    queued(root, "dictionaries")
    b, _ = given(root)
    assert cli(root, "done", "r1/dictionaries-01", "--commit") == 2     # nobody has looked
    Path(b["write"]).write_text("{Uwe'len}\n", encoding="utf-8")
    assert cli(root, "done", "r1/dictionaries-01", "--commit") == 0
    row, = db.stored(root, "as_printed")
    assert row["form"] == form and "scan" in row["note"]


# --- the second reader, told nothing --------------------------------------------------------

def test_a_claim_about_the_print_goes_to_a_second_reader_who_is_told_nothing(book, capsys):  # noqa: F811
    x = filed(book, "teh spirits", "a slip", M, reads="the spirits", kind="misprint")
    filed(book, "barked again", "reads oddly", M, kind="layout")
    word, = strips.raised("1-021", book)
    assert (word["id"], word["line"], word["second"]) == (x["id"], "0", "")
    prompt = strips.prompt("1-021", book, [word], [Path("a.png")])
    assert "teh" not in prompt and "slip" not in prompt
    assert main(["reading", "blind", "1-021", word["place"], "--value", "teh", "--by", "model:b",
                 "--root", str(book)]) == 0
    note, = I.get(book, x["id"])["notes"]
    assert note["by"] == "model:b" and note["text"].endswith("teh")
    assert strips.raised("1-021", book)[0]["second"] == "teh"
    row, = said(capsys, book, "review", "--by", C)["out"]["issues"][:1]
    assert row["second"] == "teh"


def test_of_a_word_quoted_twice_the_second_reader_is_shown_the_one_in_question(book):  # noqa: F811
    filed(book, "The dog barked, and the man heard it. The dog", "sense", M, kind="misprint",
          reads="The dog barked, and the man heard it. A dog")
    word, = strips.raised("1-021", book)
    assert (word["line"], word["form"]) == ("2", "The")


def test_what_follows_the_word_in_question_says_which_copy_it_is(book):  # noqa: F811
    filed(book, "The dog barked again", "sense", M, kind="misprint", reads="A dog barked again")
    word, = strips.raised("1-021", book)
    assert (word["line"], word["form"]) == ("2", "The")


def test_a_mark_by_itself_is_shown_with_the_word_beside_it():
    x = {"quote": "the camp , and", "reads": "the camp and"}
    assert I.in_question(x)[0] == "camp ,"


def test_the_prompt_for_issues_is_one_for_several_pages(book, capsys):  # noqa: F811
    filed(book, "teh spirits", "a slip", M, kind="misprint")
    capsys.readouterr()
    assert main(["reading", "blind", "1-021", "--raised", "--root", str(book)]) == 0
    err = capsys.readouterr().err
    assert err.count("PROMPT for one blind-reader") == 1 and "Places: 0@" in err


def test_a_prompt_for_several_pages_names_their_folder_once(book):  # noqa: F811
    sheet = lambda r: book / f"review/{r}/blind/strips-{r}.png"
    said = strips.prompts([(r, [{"place": "0@5"}, {"place": "2@9"}], [sheet(r)])
                           for r in ("1-021", "1-022")], book)
    assert said.count(f"{book}/review/REF/blind/") == 1
    assert "1-022: strips-1-022.png | 0@5 2@9" in said and "reading blind REF PLACE" in said


# --- the coordinator ------------------------------------------------------------------------

def test_a_coordinator_is_handed_what_others_filed_and_who_settles_it(book, capsys):  # noqa: F811
    filed(book, "teh spirits", "a slip", M, reads="the spirits", kind="misprint")
    filed(book, "Uweˊlen", "for Uwelen", M, reads="Uwelen", kind="misprint")
    filed(book, "heard it", "the scan has: hears it", M, reads="hears it", kind="misreading")
    filed(book, "barked", "mine", C)
    filed(book, "the man", "the editor's own", "ed")
    I.file(book, "entry", "place:uwelen", "every one is the cape", M, kind="link")
    got = said(capsys, book, "review", "--by", C)["out"]
    assert [(r["id"], r["settles"]) for r in got["issues"]] == [
        (1, "you"), (2, "the editor"), (3, "the editor"), (6, "the editor")]
    assert "teh spirits went there" in got["issues"][0]["at"]


# --- the same pages read again --------------------------------------------------------------

def test_a_share_is_drawn_from_all_over_and_the_same_again():
    refs = [f"1-{n:03}" for n in range(1, 101)]
    got = R.drawn(refs, 20, "chukchi")
    assert [(int(r[2:]) - 1) // 20 for r in got] == [0, 1, 2, 3, 4]
    assert got == R.drawn(refs[::-1], 20, "chukchi") != R.drawn(refs, 20, "koryak")


def test_single_pages_read_in_full_go_to_one_reader_each_with_its_neighbours(book):  # noqa: F811
    for n in range(22, 28):
        stores(book, f"1-0{n}", [("MainZone-P", lines_at([f"Page {n} says this."]))])
        generate(f"1-0{n}", book)
    copy, id_ = R.lay(["1-022", "1-025"], book, M)
    b, = R.load(copy, id_)["batches"]
    assert b["asks"] == ["1-022", "1-025"]
    text = Path(R.claim(copy, id_)["read"]).read_text(encoding="utf-8")
    R.clear(book)
    assert text.index("## 1-022") < text.index("Page 23 says") < text.index("Page 24 says") \
        < text.index("## 1-025") < text.index("Page 26 says")
    assert "## 1-023" not in text and text.count("for the sense") == 4
    assert [x["asks"] for x in R.cut(book, "r1", "pages", ["1-022", "1-025"], M)["batches"]] == [
        ["1-022"], ["1-025"]]


def test_a_full_reading_is_done_in_a_copy_that_holds_no_issue(book, capsys):  # noqa: F811
    filed(book, "teh spirits", "a slip", M, kind="misprint")
    assert cli(book, "twice", "1-021", "--by", "model:b", "--commit") == 0
    copy = R.copy_of(book)
    assert I.load(copy) == [] and len(I.load(book)) == 1
    id_, = R.here(copy)
    b = R.claim(copy, id_)
    text = Path(b["read"]).read_text(encoding="utf-8")
    assert "in full" in text and "a slip" not in text
    I.file(copy, "words", "1-021", "a slip", "model:b", quote="teh", kind="misprint")
    assert len(I.load(book)) == 1
    assert cli(book, "twice", "1-021", "--by", "model:b", "--commit") != 0      # one at a time
    assert cli(book, "twice", "--clear", "--commit") == 0 and not copy.exists()
    assert "teh" in page(book)
