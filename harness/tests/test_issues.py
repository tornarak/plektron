"""The issues on the finished edition (`harness/issues.py`): filed, found again, settled, and
a fix written where its kind lives."""
from __future__ import annotations

import dataclasses
import json
import shutil
from pathlib import Path

import pytest

from harness import issues as I
from harness import rulings, text
from harness import rulings_db as db
from harness.cli import main
from harness.generate import generate
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")

M = "model:a"
LINES = ["They came to Uweˊlen in the spring, and teh spi-",
         "rits went there with them. The dog barked, and the",
         "man heard it. The dog barked again at the man."]


@pytest.fixture
def book(tmp_path: Path) -> Path:
    (tmp_path / "workspace.json").write_text("{}")
    root = tmp_path / "one"
    root.mkdir()
    (root / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "prose_langs": ["en"], "native_langs": ["ckt", "ypk"]}))
    stores(root, "1-021", [("MainZone-P", lines_at([nfd(t) for t in LINES]))])
    assert main(["ruling", "create", "--commit", "--root", str(root)]) == 0
    entry(root, "place:uwelen", review="ed", aliases=[("Uwelen", True)])
    entry(root, "event:thaw", review="ed", aliases=[("spring", False)])
    generate("1-021", root)
    return root


def cli(root: Path, *argv: str) -> int:
    return main(["issue", *argv, "--root", str(root)])


def filed(root: Path, words: str, says: str = "wrong", by: str = "ed", **kw) -> dict:
    return I.file(root, "words", "1-021", says, by, quote=words, **kw)


def page(root: Path) -> str:
    return (root / "tei" / "chukchi-1-021.xml").read_text(encoding="utf-8")


# --- filing and finding -------------------------------------------------------------------

def test_words_are_kept_with_the_line_they_start_on(book):
    x = filed(book, "teh spirits went", "a slip")
    assert (x["id"], x["ref"], x["state"], x["by"]) == (1, "1-021", "open", "ed")
    ids = [r["line_id"] for r in db._page(book, "1-021")]
    assert x["line"] == ids[0]                      # across the line end, by its first word
    assert I.get(book, 1)["quote"] == "teh spirits went"


def test_a_note_mark_or_a_line_break_in_the_words_does_not_matter(book):
    assert I.find(book, "1-021", "teh\nspirits¹ went").words == "teh spirits went"


def test_of_two_places_the_one_that_stands_in_the_same_words(book):
    first = I.find(book, "1-021", "dog barked", before="with them. The ", after=", and the")
    second = I.find(book, "1-021", "dog barked", before="heard it. The ", after=" again at")
    assert first.index != second.index


def test_the_fix_goes_where_the_words_were_chosen(book):
    """1-281 of the *Materials* has one exchange twice, with its dash and without: looked for
    by the changed word alone, the dash went to the first, which had it."""
    from harness.doubts import page_line
    stores(book, "1-021", [("MainZone-P", lines_at(
        ["“Is it he?” — “Who else?” He went home.", "They met, and one more said, “Is it",
         "he?” “Who else?” He went home."]))])
    x = filed(book, "“Is it he?” “Who else?”", reads="“Is it he?” — “Who else?”",
              kind="misreading")
    I.accept(book, x["id"], "ed")
    assert [page_line("1-021", i, book)["text"] for i in (0, 2)] == [
        "“Is it he?” — “Who else?” He went home.", "he?” — “Who else?” He went home."]


def test_a_stop_alone_tells_two_places_apart(book):
    comma, none = (I.find(book, "1-021", w) for w in ("dog barked,", "dog barked"))
    assert comma.index == 1 and none.index == 2


def test_what_an_issue_is_about_is_cut_from_the_scan(book, tmp_path, capsys):
    from PIL import Image

    from harness import issue_looks as looks
    x = filed(book, "teh", "a slip", reads="the", kind="misprint")
    strip = looks.cut(book, x)
    assert looks.RED in {c for _, c in strip.getcolors(1 << 20)}          # the bar under the word
    assert looks.cut(book, I.file(book, "entry", "place:uwelen", "no picture", "ed")) is None
    assert cli(book, "look", "1", "2", "--out", str(tmp_path / "out")) == 0
    assert cli(book, "look", "1:misreading=thee", "--out", str(tmp_path / "out")) == 0
    sheets = sorted((tmp_path / "out").glob("*.png"))
    assert len(sheets) == 2 and all(Image.open(p).width > 1800 for p in sheets)
    assert str(sheets[0]) in capsys.readouterr().out and I.get(book, 1)["state"] == "open"
    assert cli(book, "look", "one") == 2 and cli(book, "look", "1:slip") == 2


def test_a_correction_shows_what_goes_and_what_comes_under_the_print(book):
    from harness import issue_looks as looks
    x = filed(book, "teh spirits", "a slip", reads="the spirits", kind="misprint")
    colours = {c for _, c in looks.cut(book, x).getcolors(1 << 20)}
    assert {looks.GONE, looks.NEW} <= colours
    link = filed(book, "dog barked", "wrong", reads="none", kind="link")
    colours = {c for _, c in looks.cut(book, link).getcolors(1 << 20)}
    assert not {looks.GONE, looks.NEW} & colours        # where a name leads is no other wording


def test_a_word_is_found_by_its_width_where_the_gaps_do_not_tell():
    from PIL import Image, ImageDraw

    from harness import issue_looks as looks
    img = Image.new("L", (700, 60), 255)
    pen, font, x, at = ImageDraw.Draw(img), looks._font(40), 10, []
    for word, after in (("children", 14), (";", 26), ("and", 12), ("the", 30), ("language", 0)):
        pen.text((x, 0), word, fill=0, font=font)
        at.append(x)
        x += round(pen.textlength(word, font=font)) + after
    got = looks._by_width(img, "children; and the language")
    assert [abs(a - b) < 6 for (a, _), b in zip(got, [at[0], *at[2:]], strict=True)] == [True] * 4


def test_a_paragraph_the_page_runs_on_is_opened_where_its_first_words_are(book):
    x = filed(book, "went there with them", "a new paragraph opens further on", M, kind="layout",
              reads="¶ man heard it")
    with pytest.raises(I.IssueError, match="only the editor"):
        I.accept(book, x["id"], M)
    was = page(book).count("<p")
    got = I.accept(book, x["id"], "ed")
    assert got["issue"]["state"] == "fixed" and got["pages"] == ["1-021"]
    assert page(book).count("<p") == was + 1 and "and the</p>" in page(book).replace("\n", "")
    again = filed(book, "man heard it", "again", kind="layout", reads="¶ man heard it")
    with pytest.raises(I.IssueError, match="opens a paragraph already"):
        I.accept(book, again["id"], "ed")
    for reads, why in (("¶ dog barked", "does not begin a line"), ("wider", "only a paragraph")):
        with pytest.raises(I.IssueError, match=why):
            I.accept(book, again["id"], "ed", reads=reads)


@pytest.mark.parametrize("kw,why", [
    ({"words": "no such words"}, "does not say"),
    ({"words": "—"}, "at least one word"),
    ({"words": "spring", "says": ""}, "say what is wrong"),
    ({"words": "spring", "kind": "odd"}, "is no kind"),
    ({"words": "spring", "reads": "spring"}, "is what it says"),
    ({"words": "spring", "by": "somebody"}, "model:NAME"),
])
def test_what_cannot_be_filed(book, kw, why):
    with pytest.raises(I.IssueError, match=why):
        filed(book, kw.pop("words"), **kw)
    assert I.load(book) == []


def test_an_issue_on_nothing_that_is_there_is_refused(book):
    for on, target in (("entry", "place:nowhere"), ("figure", "1-021/009"),
                       ("annotation", "notice:none")):
        with pytest.raises(I.IssueError, match="there is no"):
            I.file(book, on, target, "wrong", "ed")
    assert I.file(book, "entry", "place:uwelen", "wrong", "ed")["ref"] == ""


def test_the_same_thing_is_not_said_twice_while_it_is_open(book):
    filed(book, "teh spirits", "a slip", M)
    with pytest.raises(I.IssueError, match="#1 says that already"):
        filed(book, "teh spirits", "a slip", "model:b")
    I.settle(book, 1, "dismissed", "ed", "it is meant")
    assert filed(book, "teh spirits", "a slip")["id"] == 2


def test_a_report_without_commit_files_nothing(book):
    assert cli(book, "new", "1-021", "--words", "teh", "--says", "x", "--by", "ed") == 0
    assert I.load(book) == []


# --- look again ---------------------------------------------------------------------------

def test_words_that_are_gone_are_said_to_be_and_nothing_is_stored(book):
    filed(book, "The dog barked, and the")
    assert [x["again"] for x in I.listed(book)] == [False]
    from harness import doubts
    was = doubts.page_line("1-021", 1, book)["text"]
    doubts.answer("1-021", 1, book, was.replace("dog", "cat"), commit=True)
    assert [(x["again"], x["state"]) for x in I.listed(book)] == [(True, "open")]
    doubts.answer("1-021", 1, book, was, commit=True)
    assert [x["again"] for x in I.listed(book)] == [False]


# --- settling -----------------------------------------------------------------------------

def test_a_closed_issue_says_why_and_can_be_opened_again(book):
    filed(book, "teh", by=M)
    with pytest.raises(I.IssueError, match="say why"):
        I.settle(book, 1, "dismissed", "ed")
    x = I.settle(book, 1, "dismissed", "ed", "it is dialect")
    assert (x["state"], x["why"], x["closed_by"]) == ("dismissed", "it is dialect", "ed")
    assert I.listed(book) == []
    assert I.settle(book, 1, "open", "ed")["closed_by"] == ""


def test_a_model_closes_nothing_of_the_editors(book):
    filed(book, "teh", reads="the", kind="misprint")
    for act in (lambda: I.settle(book, 1, "dismissed", M, "no"), lambda: I.accept(book, 1, M)):
        with pytest.raises(I.IssueError, match="the editor's to close"):
            act()
    assert I.reply(book, 1, "I see teh too", M)["notes"][0]["by"] == M
    assert I.settle(book, 1, "yours", M, "yes or no?")["state"] == "yours"
    filed(book, "barked, and", by=M)
    I.settle(book, 2, "dismissed", "ed", "no")
    with pytest.raises(I.IssueError, match="closed by the editor"):
        I.settle(book, 2, "open", M)


# --- a fix goes where its kind lives --------------------------------------------------------

def test_a_misprint_accepted_is_a_ruling_and_on_the_page(book):
    filed(book, "teh", reads="the", kind="misprint")
    got = I.accept(book, 1, "ed")
    assert got["pages"] == ["1-021"] and got["issue"]["state"] == "fixed"
    assert [(r["printed"], r["corrected"], r["by"]) for r in db.stored(book, "misprint")] == [
        ("teh", "the", "ed")]
    assert '<sic>teh</sic><corr resp="#gt">the</corr>' in page(book)
    with pytest.raises(I.IssueError, match="is fixed already"):
        I.accept(book, 1, "ed")


def test_a_models_misprint_stands_unreviewed_and_never_on_a_native_word(book):
    filed(book, "teh", reads="the", kind="misprint", by=M)
    I.accept(book, 1, M)
    assert '<corr resp="#llm">the</corr>' in page(book)
    filed(book, nfd("Uweˊlen"), reads=nfd("Uweˊlek"), kind="misprint", by=M)
    with pytest.raises(I.IssueError, match="only the editor corrects a native word"):
        I.accept(book, 2, M)
    assert I.get(book, 2)["state"] == "open"


def test_a_misreading_changes_the_line_and_is_the_editors_alone(book):
    filed(book, "man heard", reads="men heard", kind="misreading", by=M)
    with pytest.raises(I.IssueError, match="only the editor"):
        I.accept(book, 1, M)
    I.accept(book, 1, "ed")
    assert "men heard it." in page(book)
    # Words that run over a line end stand on no one line: nothing is written.
    filed(book, "the men", reads="a men", kind="misreading")
    with pytest.raises(I.IssueError, match="reading screen"):
        I.accept(book, 2, "ed")
    assert I.get(book, 2)["state"] == "open"


@pytest.mark.parametrize("kind", ["misprint", "misreading"])
def test_a_fix_over_a_line_end_is_made_on_the_words_that_differ(book, kind):
    filed(book, "with them. The dog barked, and the man heard it",
          reads="with them. The dog barked, and the men heard it", kind=kind)
    I.accept(book, 1, "ed")
    assert I.get(book, 1)["state"] == "fixed"
    assert ("<corr resp=\"#gt\">men heard</corr>" if kind == "misprint" else
            "and the\nmen heard it. The dog") in page(book)


@pytest.mark.parametrize("was,now,alike", [
    ("a b c", "a x c", (1, 1)), ("a b", "a the b", (0, 1)), ("a the b", "a b", (0, 1)),
    ("a", "b", (0, 0)), ("a a", "a a a", (0, 1))])
def test_the_words_that_differ(was, now, alike):
    assert I._differing(was, now) == alike


def test_a_link(book):
    filed(book, "spring", reads="event:thaw", kind="link")
    I.accept(book, 1, "ed")
    assert 'ref="event:thaw"' in page(book)
    filed(book, "man heard", reads="place:nowhere", kind="link")
    with pytest.raises(I.IssueError, match="no entry"):
        I.accept(book, 2, "ed")
    assert I.get(book, 2)["state"] == "open" and len(db.stored(book, "entity_link")) == 1


@pytest.fixture
def heard(book) -> Path:
    """The page with a link on it that an approved spelling makes."""
    entry(book, "event:hearing", review="ed", aliases=[("man heard", True)])
    generate("1-021", book)
    assert 'ref="event:hearing" resp="#mz">man heard</rs>' in page(book)
    return book


@pytest.mark.parametrize("words", ["man heard", "and the man heard it"])
def test_a_link_an_approved_spelling_makes_is_taken_off_on_its_line(heard, words):
    filed(heard, words, reads="none", kind="link", by=M)
    got = I.accept(heard, 1, "model:b")
    assert got["pages"] == ["1-021"] and got["issue"]["state"] == "fixed"
    assert "event:hearing" not in page(heard)
    line = db._page(heard, "1-021")[2]["line_id"]
    assert [(r["line"], r["form"]) for r in db.stored(heard, "entity_link")] == [
        (line, "man heard")]


def test_a_ruling_on_one_line_sends_an_approved_spelling_elsewhere(heard):
    line = db._page(heard, "1-021")[2]["line_id"]
    db.rule(heard, "entity_link", {"line": line, "form": "man heard", "entity": "event:thaw",
                                   "note": ""}, by=M, commit=True)
    generate("1-021", heard)
    assert 'ref="event:thaw" resp="#llm">man heard</rs>' in page(heard)


def test_a_phrase_is_ruled_on_by_the_doubtful_name_in_it(book):
    """`Compare Bogdanovitch, Chapter V` (1-091): the name is what a ruling is kept by."""
    entry(book, "event:hearing", review="ed", aliases=[("man heard", True)])
    entry(book, "event:thaw", review="ed", aliases=[("man heard", True)])
    generate("1-021", book)
    filed(book, "and the man heard it", reads="event:thaw", kind="link", by=M)
    I.accept(book, 1, "model:b")
    assert [r["form"] for r in db.stored(book, "entity_link")] == ["man heard"]
    assert 'ref="event:thaw" resp="#llm">man heard</rs>' in page(book)


def test_words_with_two_links_or_none_must_be_chosen_again(heard):
    entry(heard, "event:barking", review="ed", aliases=[("barked again", True)])
    filed(heard, "man heard it. The dog barked again", reads="none", kind="link")
    with pytest.raises(I.IssueError, match="man heard, barked again"):
        I.accept(heard, 1, "ed")
    filed(heard, "went there with them", reads="none", kind="link")
    with pytest.raises(I.IssueError, match="links nothing"):
        I.accept(heard, 2, "ed")
    assert db.stored(heard, "entity_link") == []


def test_a_link_to_an_entry_without_the_spelling_asks_and_then_adds_it(book):
    from harness.entities import load as entries
    stores(book, "1-022", [("MainZone-P", lines_at(["The man heard a dog."]))])
    generate("1-022", book)
    filed(book, "man heard", reads="event:thaw", kind="link")
    was = page(book)
    with pytest.raises(I.NoSpelling, match="changes 2 page") as e:
        I.accept(book, 1, "ed")
    assert e.value.pages == ["1-021", "1-022"]
    assert page(book) == was and I.get(book, 1)["state"] == "open"
    got = I.accept(book, 1, "ed", spelling=True)
    assert got["pages"] == ["1-021", "1-022"] and got["issue"]["state"] == "fixed"
    assert ">man heard</rs>" in page(book)
    row = next(t for t in entries(book)["event:thaw"]["aliases"] if t["form"] == "man heard")
    assert row["auto"] is True and db.stored(book, "entity_link") == []


def test_another_entrys_name_is_sent_here_on_its_line_alone(heard):
    """`Chukchee fair` on 1-078, which is the Anui fair and has its own entry elsewhere."""
    stores(heard, "1-022", [("MainZone-P", lines_at(["The man heard a dog."]))])
    generate("1-022", heard)
    filed(heard, "man heard", reads="event:thaw", kind="link")
    assert I.accept(heard, 1, "ed")["pages"] == ["1-021"]
    assert 'ref="event:thaw" resp="#gt">man heard</rs>' in page(heard)
    assert 'ref="event:hearing"' in (
        heard / "tei" / "chukchi-1-022.xml").read_text(encoding="utf-8")


def test_of_a_name_its_line_prints_twice_the_one_chosen_is_sent(heard):
    """`Cape Alutorsky; and the real Cape Alutorsky` (1-359)."""
    stores(heard, "1-022", [("MainZone-P", lines_at(["A man heard; the real man heard, too."]))])
    generate("1-022", heard)
    I.file(heard, "words", "1-022", "the first", "ed", quote="A man heard", after="the real",
           reads="event:thaw", kind="link")
    I.accept(heard, 1, "ed", here=True)
    got = (heard / "tei/chukchi-1-022.xml").read_text(encoding="utf-8")
    assert '<rs ref="event:thaw" resp="#gt">man heard</rs>; the real <rs ref="event:hearing"' in got
    assert [r["form"] for r in db.stored(heard, "entity_link")] == ["man heard#1"]


def test_the_one_name_in_wider_words_may_be_sent_there_alone(heard):
    """`settled at Cape Olutorsky`: a spelling of nothing, with a name in it."""
    filed(heard, "and the man heard it", reads="event:thaw", kind="link")
    with pytest.raises(I.NoSpelling) as e:
        I.accept(heard, 1, "ed")
    assert e.value.name == "man heard"
    I.accept(heard, 1, "ed", here=True)
    assert [r["form"] for r in db.stored(heard, "entity_link")] == ["man heard"]
    assert 'ref="event:thaw" resp="#gt">man heard</rs>' in page(heard)


def test_a_spelling_another_entry_has_is_not_added(book):
    entry(book, "event:hearing", review="ed", aliases=[("man heard", False)])
    filed(book, "man heard", reads="event:thaw", kind="link")
    with pytest.raises(I.IssueError, match="event:hearing has the spelling"):
        I.accept(book, 1, "ed", spelling=True)
    assert I.get(book, 1)["state"] == "open" and db.stored(book, "entity_link") == []


def test_a_card_is_told_from_an_entry_that_is_not_there(book):
    filed(book, "man heard", reads="disambig:hearing", kind="link")
    with pytest.raises(I.IssueError, match="is the card of a word"):
        I.accept(book, 1, "ed")


def test_a_language(book):
    filed(book, nfd("Uweˊlen"), reads="ypk", kind="language")
    I.accept(book, 1, "ed")
    assert rulings.languages(book)[nfd("Uweˊlen")][0] == "ypk"
    assert 'xml:lang="ypk"' in page(book)


@pytest.mark.parametrize("word", ["kret", "-ret"])
def test_a_native_word_in_plain_letters_is_ruled_on_its_line(book, word):
    stores(book, "1-022", [("MainZone-P", lines_at([f"they say {word}, a set of boys."]))])
    generate("1-022", book)
    I.file(book, "words", "1-022", "native", "ed", quote=f"{word},", reads="ckt",
           kind="language")
    assert I.accept(book, 1, "ed")["issue"]["state"] == "fixed"
    assert [(r["form"], r["lang"]) for r in db.stored(book, "language_here")] == [(word, "ckt")]
    assert f">{word}<" in (book / "tei" / "chukchi-1-022.xml").read_text(encoding="utf-8")


def test_one_that_changes_no_page_is_not_called_fixed(book):
    filed(book, nfd("Uweˊlen"), reads="ypk", kind="language")
    I.accept(book, 1, "ed")
    filed(book, nfd("Uweˊlen"), "still wrong", reads="ypk", kind="language")
    got = I.accept(book, 2, "ed")
    assert got["pages"] == [] and got["issue"]["state"] == "open"
    assert "no page changed" in got["issue"]["notes"][0]["text"]


def test_a_join_is_ruled_under_the_page_after_the_turn(book):
    stores(book, "1-022", [("MainZone-Continued", lines_at(["and then he went home."]))])
    generate("1-022", book)
    generate("1-021", book)
    I.file(book, "page", "1-022", "one paragraph", "ed", reads="fresh", kind="join")
    I.accept(book, 1, "ed")
    assert [(r["page"], r["ruling"]) for r in db.stored(book, "page_join")] == [
        ("1-022", "fresh")]
    filed(book, "dog barked, and", reads="fresh", kind="join")
    with pytest.raises(I.IssueError, match="do not run over a page turn"):
        I.accept(book, 2, "ed")


def test_what_has_no_store_is_mended_by_hand(book):
    I.file(book, "page", "1-021", "the heading is too large", "ed", kind="layout")
    with pytest.raises(I.IssueError, match="mend it, then mark it fixed"):
        I.accept(book, 1, "ed", reads="x")
    assert I.settle(book, 1, "fixed", "ed", "a rule in edition.css")["state"] == "fixed"


# --- beside the rulings, and none of them ---------------------------------------------------

def test_filing_one_makes_no_page_look_out_of_date(book):
    from harness.generate import built
    assert not {*I.TABLES} & {*db.TABLES}
    assert built("1-021", book) != "stale"
    was, asked = text._stamp(book), db._take
    try:
        db._take = lambda d: pytest.fail("the rulings were read again for an issue")
        filed(book, "teh")
        assert built("1-021", book) != "stale" and text._stamp(book) == was
    finally:
        db._take = asked
    filed(book, "barked, and")
    assert [x["id"] for x in I.load(book)] == [1, 2]


def test_a_database_made_before_them_gets_the_tables_with_the_first(book):
    with db._alone(book) as d:
        db._sql(d, "drop table `issue`; drop table `issue_note`; "
                   "call dolt_commit('-Am', 'as it was');")
    assert I.load(book) == []
    assert filed(book, "teh")["id"] == 1
    assert len(I.load(book)) == 1


def test_a_second_readers_copy_holds_none(book, tmp_path):
    filed(book, "teh")
    other = tmp_path / "copy" / "one"
    shutil.copytree(book, other)
    (tmp_path / "copy" / "workspace.json").write_text("{}")
    db.copy_without(book, other, {"1-099"})
    assert I.load(other) == [] and len(I.load(book)) == 1


def test_two_books_number_their_own(book):
    two = book.parent / "two"
    two.mkdir()
    (two / "project.json").write_text('{"stem": "other", "native_langs": ["ckt"]}')
    (two / "gt" / "ocr").mkdir(parents=True)
    filed(book, "teh")
    assert I.file(two, "page", "1-001", "odd", "ed")["id"] == 1
    assert len(I.load(book)) == len(I.load(two)) == 1


# --- the commands ---------------------------------------------------------------------------

def test_the_commands_do_what_the_screen_does(book, capsys):
    assert cli(book, "new", "1-021", "--words", "teh", "--says", "a slip", "--reads", "the",
               "--kind", "misprint", "--by", M, "--commit") == 0
    assert cli(book, "new", "place:uwelen", "--says", "no picture", "--by", "ed",
               "--commit") == 0
    assert cli(book, "reply", "1", "so do I", "--by", "ed", "--commit") == 0
    capsys.readouterr()
    assert cli(book, "list", "--all", "--json") == 0
    rows = json.loads(capsys.readouterr().out)
    assert [(r["id"], r["on"], r["replies"]) for r in rows] == [(1, "1-021", 1),
                                                                (2, "place:uwelen", 0)]
    assert cli(book, "list", "1-021", "--by", "agents", "--json") == 0
    assert [r["id"] for r in json.loads(capsys.readouterr().out)] == [1]
    assert cli(book, "answer", "1", "--accept", "--by", "ed", "--commit") == 0
    assert cli(book, "answer", "2", "--dismiss", "it needs none", "--by", "ed", "--commit") == 0
    assert I.listed(book) == []
    assert cli(book, "answer", "1", "--by", "ed") == 2
    assert cli(book, "show", "1", "2") == 0


def test_words_are_found_as_they_are_spelled_and_whole(book):
    stores(book, "1-022", [("MainZone-P", lines_at(
        ["Three fawn-skins were being sold, and", "five fawns-kins be sold."]))])
    generate("1-022", book)
    assert I.find(book, "1-022", "fawns-kins").index == 1
    assert I.find(book, "1-022", "fawn-skins").index == 0
    assert I.find(book, "1-022", "be").index == 1


def test_several_are_settled_with_one_build(book, capsys, monkeypatch):
    built = []
    was = I._build
    monkeypatch.setattr(I, "_build", lambda root, refs: built.append(set(refs)) or was(root, refs))
    filed(book, "teh", "a slip", M, reads="the", kind="misprint")
    filed(book, "man heard", "what is this", M)                  # nothing to write
    filed(book, "barked, and", "a comma", M, reads="barked and", kind="misprint")
    assert cli(book, "answer", "1", "2", "3", "--accept", "--by", "model:b", "--commit",
               "--json") == 1                                     # one was refused, two went in
    rows = json.loads(capsys.readouterr().out)
    assert [(r["id"], r["state"], bool(r["refused"])) for r in rows] == [
        (1, "fixed", False), (2, "open", True), (3, "fixed", False)]
    assert len(built) == 1 and "<corr" in page(book)
    filed(book, "The dog", "one", M)
    assert cli(book, "answer", "2", "4", "--dismiss", "no fault", "--by", "ed", "--commit") == 0
    assert I.listed(book) == []


def test_the_last_words_of_a_passage_are_found_and_run_on_to_no_page(book):
    got = I.find(book, "1-021", "at the man.")
    assert got is not None and (got.words, got.onto) == ("at the man.", "")
    assert filed(book, "at the man.", "which man?")["quote"] == "at the man."


# --- taken out ----------------------------------------------------------------------------

def test_a_deleted_issue_takes_its_replies_and_keeps_its_number(book):
    filed(book, "teh", "a")
    I.reply(book, 1, "b", "ed")
    gone = I.remove(book, 1)
    assert (gone["id"], [n["text"] for n in gone["notes"]]) == (1, ["b"])
    assert I.load(book) == [] and filed(book, "teh", "a")["id"] == 2
    assert I.get(book, 2)["notes"] == []


def test_an_undone_issue_gives_its_number_back(book):
    from harness import undo
    filed(book, "teh", "a")
    undo.undo(book, undo.last(book).commit)
    assert filed(book, "teh", "a")["id"] == 1


def test_a_reply_after_one_deleted_from_the_middle(book):
    filed(book, "teh", "a")
    for t in "xyz":
        I.reply(book, 1, t, "ed")
    I.remove(book, 1, note=2)
    I.reply(book, 1, "w", "ed")
    assert [(n["n"], n["text"]) for n in I.get(book, 1)["notes"]] == [(1, "x"), (3, "z"), (4, "w")]


def test_what_is_not_there_is_not_deleted(book):
    filed(book, "teh", "a")
    with pytest.raises(I.IssueError, match="no issue #2"):
        I.remove(book, 2)
    with pytest.raises(I.IssueError, match="no reply 1"):
        I.remove(book, 1, note=1)
    assert len(I.load(book)) == 1


def test_a_fix_outlives_its_issue(book):
    filed(book, "teh", reads="the", kind="misprint")
    I.accept(book, 1, "ed")
    I.remove(book, 1)
    assert I.load(book) == [] and len(db.stored(book, "misprint")) == 1


def test_the_command_deletes_with_commit_and_says_what_stays(book, capsys):
    filed(book, "teh", "a slip")
    I.reply(book, 1, "so it is", "ed")
    capsys.readouterr()
    assert cli(book, "delete", "1") == 0 and len(I.load(book)) == 1
    said = capsys.readouterr()
    assert "so it is" in said.out and "stays in the history" in said.err
    assert "ruling undo" not in said.err                        # the reply is newer
    assert cli(book, "delete", "1", "--reply", "1") == 0
    assert "ruling undo" in capsys.readouterr().err             # the last save is that reply
    assert cli(book, "delete", "1", "--reply", "1", "--commit") == 0
    assert I.get(book, 1)["notes"] == []
    I.settle(book, 1, "dismissed", "ed", "no")
    capsys.readouterr()
    assert cli(book, "delete", "1", "--commit") == 0 and I.load(book) == []
    assert "file it again" in capsys.readouterr().err
    assert cli(book, "delete", "1") != 0


def test_no_trace_is_promised_only_of_this_books_last_save_unpushed(book, monkeypatch):
    from harness import undo
    filed(book, "teh", "a")
    x, was = I.get(book, 1), undo.last(book)
    assert "no trace" in I.leaves(book, x)[0]
    for other in ({"book": "koryak"}, {"pushed": True}):
        monkeypatch.setattr(undo, "last", lambda _, o=other: dataclasses.replace(was, **o))
        assert "no trace" not in I.leaves(book, x)[0]


def test_a_reply_whose_issue_is_gone_hides_no_other(book):
    """Deleted here and replied to in another clone, the two are merged without a conflict."""
    filed(book, "teh", "a")
    db._sql(db.home(book), db._commit(["insert into `issue_note` values ('chukchi', 7, 1, 'ed', "
                                       "'late', '2027-01-01');"], "merged", "ed"))
    assert [x["id"] for x in I.load(book)] == [1]
