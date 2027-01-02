"""What a page is not asked about: the pieces of a corrected misprint, and a note whose mark
the generator cannot place."""
from __future__ import annotations

from harness import questions as Q
from harness.tests.test_generate import lines_at, ruled, stores
from harness.tests.test_lexicon_tokens import nfd

REF = "1-021"


def test_a_word_the_print_parts_is_asked_about_as_the_one_word_it_is(tmp_path):
    """`3-134` prints `Eˊrmeč ɪn` with a space in it, and each half was asked about."""
    stores(tmp_path, REF, [("MainZone-P", lines_at([nfd("In the tale of (Eˊrmeč ɪn) he dies.")]))])
    forms = lambda: [nfd(r["form"]) for r in Q.ask(tmp_path, [REF], ("word",))["word"]]
    assert forms() == [nfd("Eˊrmeč"), nfd("ɪn")]
    line = Q.ask(tmp_path, [REF], ("word",))["word"][0]["occurrences"][0]["line"]
    ruled(tmp_path, "misprint", f"{line} | {nfd('Eˊrmeč ɪn')} | {nfd('Eˊrmečɪn')}", note="one word")
    assert forms() == [nfd("Eˊrmečɪn")]


def test_a_note_that_opens_with_a_star_has_a_mark(tmp_path):
    def asked(text: str) -> int:
        stores(tmp_path, REF, [("MainZone-P", lines_at(["A line of the text.¹"])),
                               ("MarginTextZone-Notes", lines_at([text, "¹ A real one."], 245))])
        return len(Q.ask(tmp_path, [REF], ("note_runover",))["note_runover"])
    assert asked("and so it ran on from the page before.") == 1
    assert asked("*) Samples of the materials.") == 0


def test_a_compound_put_right_is_asked_about_as_it_should_be(tmp_path):
    """`2-030`'s caption prints `em-g̣îˊthilɪ-neˊlyi`: a ruling on the word as it should be
    left the question open."""
    stores(tmp_path, REF, [("MainZone-P", lines_at([nfd("It is called ran-kɪˊltak here.")]))])
    ask = lambda: [nfd(r["form"]) for r in Q.ask(tmp_path, [REF], ("compound",))["compound"]]
    assert ask() == [nfd("ran-kɪˊltak")]
    ruled(tmp_path, "misprint", f"mz_1-021_l1_1 | {nfd('ran-kɪˊltak')} | {nfd('ran-kɪˊltat')}",
          note="a slip")
    assert ask() == [nfd("ran-kɪˊltat")]
