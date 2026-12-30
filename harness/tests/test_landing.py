"""What a reader judged beside the lines goes into the rulings when the page is accepted,
under the reader's name, and what must wait for somebody else does not."""
from __future__ import annotations

import json
import shutil

import pytest

from harness import rulings as R
from harness import rulings_db as db
from harness.accept import accept, land, to_land
from harness.cli import main
from harness.doubts import answer, asked, rule
from harness.generate import build
from harness.tests.test_doubts import second
from harness.tests.test_lookup import nfd
from harness.tests.test_readings import REF, _page

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")

M = "model:a"
UWELEN = nfd("Uweˊlen")
LINES = [nfd("the camp of Uweˊlen was"), "a plian line of prose", "set above its follow",
         "and a word br", "oken there"]


@pytest.fixture
def root(tmp_path):
    _page(tmp_path, texts=LINES, flag=None)
    db.create(tmp_path)
    return tmp_path


def say(root, line: int, **fields) -> None:
    p = root / "review" / REF / "proposal.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["lines"][str(line)] |= fields
    p.write_text(json.dumps(doc), encoding="utf-8")


def go(root) -> dict:
    accept(REF, root, commit=True)
    return land([REF], root, M)


def at(line: int) -> str:
    return f"mz_{REF}_l{line + 1}"


def test_an_ordinary_misprint_goes_in_as_the_readers_and_shows(root):
    say(root, 1, misprint={"plian": "plain"})
    assert go(root) == {"landed": {"misprint": 1}, "left": []}
    row, = db.read(root, "misprint")
    assert (row["line"], row["printed"], row["corrected"], row["by"], row["review"]) == (
        at(1), "plian", "plain", M, "mz")
    assert "<sic>plian</sic>" in build(REF, root)[0]
    # It shows, and is asked about all the same: only the editor approves one.
    assert [q["ask"] for q in asked(REF, root)] == ["misprint"]
    assert go(root) == {"landed": {}, "left": []}


def test_a_misprint_in_a_word_the_line_breaks_is_kept_without_the_hyphen(root):
    """The hyphen goes when the word closes; a row holding it would then match nothing."""
    say(root, 1, text="a plian-", misprint={"plian-": "plain-"})
    assert go(root)["landed"] == {"misprint": 1}
    row, = db.read(root, "misprint")
    assert (row["printed"], row["corrected"]) == ("plian", "plain")
    assert [(q["ask"], q["form"], q["other"]) for q in asked(REF, root)] == [
        ("misprint", "plian", "plain")]
    rule(REF, 1, root, "plian- => plain-", meant=False, commit=True)
    assert asked(REF, root) == []
    row, = db.read(root, "misprint")
    assert (row["printed"], row["review"]) == ("plian", "ed")


def test_a_misprint_in_a_native_word_waits(root):
    say(root, 0, misprint={UWELEN: nfd("Uwaˊlen")})
    assert go(root)["landed"] == {}
    assert [q["ask"] for q in asked(REF, root)] == ["native misprint"]


def test_a_kept_word_counts_once_a_second_reader_read_the_same(root):
    say(root, 1, as_printed={"plian": "an i before the a, seen at 2x"})
    go(root)
    row, = db.read(root, "as_printed")
    assert (row["form"], row["by"], row["review"]) == ("plian", M, "mz")
    assert R.meant(root, REF) == frozenset()
    # The same model may read it over, told nothing. That is another reading.
    second(root, 1, "plian", "a plian line")
    go(root)
    row, = db.read(root, "as_printed")
    assert row["review"] == f"{M}/blind"
    assert R.meant(root, REF) == {"plian"}


def test_a_kept_word_the_line_breaks_goes_in_as_the_text_has_it(root):
    """A native word keeps its hyphen; the reader writes the word closed."""
    say(root, 3, text=nfd("on the “Peˊqul-"),
        resolved=nfd("Peˊqul-: U+02CA after e"),
        as_printed={nfd("Peˊqulñeiˊ"): "a stress on each half"})
    say(root, 4, text=nfd("ñeiˊ there"), resolved=nfd("ñeiˊ: U+0303 on n, U+02CA after i"))
    assert go(root) == {"landed": {"as_printed": 1}, "left": []}
    row, = db.read(root, "as_printed")
    assert (row["line"], row["form"]) == (at(3), nfd("Peˊqul-ñeiˊ"))


def test_a_word_two_readers_read_differently_makes_no_row(root):
    say(root, 1, as_printed={"plian": "an i before the a"})
    second(root, 1, "plian", "a plain line")
    assert go(root)["landed"] == {}
    assert [q["ask"] for q in asked(REF, root)] == ["letters"]


def test_a_mark_kept_at_a_lines_end_answers_the_check_and_makes_no_row(root):
    say(root, 4, text="oken there,", as_printed={"there,": "a comma"})
    assert go(root)["landed"] == {}


def test_swapped_lines_and_a_word_broken_with_no_hyphen(root):
    say(root, 1, swapped=2)
    say(root, 3, broken="broken")
    assert go(root) == {"landed": {"line_swap": 1, "hyphen": 1}, "left": []}
    row, = db.read(root, "line_swap")
    assert (row["first"], row["second"]) == (at(1), at(2)) and row["seen"]
    row, = db.read(root, "hyphen")
    assert (row["word"], row["ruling"]) == ("broken", "join")


def test_a_words_language_here_goes_in_only_where_the_word_is_ruled_another(root):
    say(root, 0, language={UWELEN: "kpy"}, meaning={UWELEN: "camp"})
    assert go(root)["landed"] == {}                      # nobody has ruled the word at all
    db.write(root, {"language": [{"form": UWELEN, "lang": "ckt", "note": "a village"}]}, "ed")
    assert go(root)["landed"] == {"language_here": 1}
    row, = db.read(root, "language_here")
    assert (row["line"], row["form"], row["lang"]) == (at(0), UWELEN, "kpy")
    assert db.read(root, "dictionary") == []


def test_a_language_the_word_already_has_is_no_news(root):
    db.write(root, {"language": [{"form": UWELEN, "lang": "ckt kpy", "note": "both"}]}, "ed")
    say(root, 0, language={UWELEN: "ckt"})
    assert go(root)["landed"] == {}


def test_a_place_already_ruled_keeps_its_ruling(root):
    say(root, 1, misprint={"plian": "plain"})
    accept(REF, root, commit=True)
    db.write(root, {"misprint": [{"line": at(1), "printed": "plian", "corrected": "pliant"}]},
             "ed")
    assert go(root)["landed"] == {}
    assert db.read(root, "misprint")[0]["corrected"] == "pliant"


def test_what_no_longer_fits_the_text_is_said_and_the_rest_goes_in(root):
    say(root, 1, misprint={"plian": "plain"})
    say(root, 2, as_printed={"follow": "no s"})
    accept(REF, root, commit=True)
    answer(REF, 1, root, text="a plain line of prose", commit=True)
    rep = go(root)
    assert rep["landed"] == {"as_printed": 1}
    assert [(r["ref"], r["table"]) for r in rep["left"]] == [(REF, "misprint")]


def test_the_command_asks_who_read_the_pages(root, capsys):
    say(root, 1, misprint={"plian": "plain"})
    argv = ["reading", "accept", REF, "--root", str(root)]
    assert main([*argv, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["pages"][0]["rulings"] == 1
    for by in ([], ["--by", "ed"]):
        assert main([*argv, *by, "--commit"]) == 2
        assert to_land(REF, root)[0] and not db.read(root, "misprint")
        assert not list(root.glob("llm/ocr/*.xml"))
    assert main([*argv, "--by", M, "--commit"]) == 0
    assert db.read(root, "misprint")[0]["by"] == M


def test_a_reading_names_the_model_that_made_it(root, capsys):
    """1 of the 1,169 readings of the two books said whose it was."""
    argv = ["reading", "accept", REF, "--root", str(root), "--commit"]
    file = root / "review" / REF / "proposal.json"
    lines = json.loads(file.read_text())["lines"]
    assert main(argv) == 2 and "by" not in json.loads(file.read_text())
    assert main([*argv, "--by", M]) == 0
    assert json.loads(file.read_text()) == json.loads(file.read_text()) | {
        "by": M, "lines": lines}
    # Accepted again, it is still that model's: nobody signs another's reading.
    assert main([*argv, "--by", M]) == 0
    capsys.readouterr()
    assert main([*argv, "--by", "model:other"]) == 1
    assert M in capsys.readouterr().out and json.loads(file.read_text())["by"] == M


def test_the_pages_images_go_with_it_and_the_strips_somebody_is_still_to_read_stay(root):
    say(root, 1, doubt={"plian": "smudged"})
    page = root / "review" / REF
    for name in ("zoom", "blind"):
        (page / name).mkdir()
    (page / "calls.jsonl").write_text("{}\n")
    argv = ["reading", "accept", REF, "--root", str(root), "--by", M]
    assert main(argv) == 0
    assert (page / "zoom").exists()
    assert main([*argv, "--commit"]) == 0
    assert not (page / "zoom").exists() and (page / "blind").exists()
    assert (page / "calls.jsonl").exists() and (page / "proposal.json").exists()
