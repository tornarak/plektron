"""Naming a book form by its key (`harness/names.py`): what resolves, what is refused."""
from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from harness import lookup, names, rulings
from harness.names import Unnamed, anywhere, expand, key_of, keyed, on_line, ordinary
from harness.refs import ref_of_line
from harness.tests.test_generate import lines_at, ruled, stores
from harness.text import book

REPO = Path(__file__).resolve().parents[2]
MATERIALS = REPO / "jesup" / "bogoras-materials"
CHUKCHEE = REPO / "jesup" / "bogoras-chukchee"
REF = "1-048"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def small(root: Path, *lines: str) -> list[str]:
    """A book of one page; its line ids."""
    stores(root, REF, [("MainZone-P", lines_at([nfd(t) for t in lines]))])
    return [r["line_id"] for r in book(root).lines(REF)]


def test_a_word_is_named_by_its_line_and_key(tmp_path):
    a, _ = small(tmp_path, "They came to Uweˊlen in spring.", "Nobody was there.")
    assert on_line(tmp_path, REF, a, "Uwe'len") == nfd("Uweˊlen")
    assert on_line(tmp_path, f"chukchi-{REF}", a, "{Uwe'len}") == nfd("Uweˊlen")


def test_a_key_not_on_the_line_is_refused(tmp_path):
    _, b = small(tmp_path, "They came to Uweˊlen in spring.", "Nobody was there.")
    with pytest.raises(Unnamed, match="not on"):
        on_line(tmp_path, REF, b, "Uwe'len")
    with pytest.raises(Unnamed, match="no line"):
        on_line(tmp_path, REF, "nope", "Uwe'len")


@pytest.mark.parametrize("line, name, form", [
    ("the suffix -ñaˊut means", "-n~a'ut", "-ñaˊut"),
    ("they shout Ho! at dogs", "Ho", "Ho"),
    ("they shout Q!x! at dogs", "Q!x!", "Q!x!"),
    ("then a bear, came", "bear", "bear"),
    ("near Nat-ᴇnmɪtaˊhɪn there", "e_nmi_ta'hi_n", "ᴇnmɪtaˊhɪn"),
    ("my “Chukchee Materials,” p. 3", "Chukchee Materials", "Chukchee Materials"),
    ("of Yaˊtirg̣ɪn keˊlet, he said", "Ya'tirg.i_n ke'let", "Yaˊtirg̣ɪn keˊlet"),
    ("Kereˊtkun’s net", "Kere'tkun", "Kereˊtkun")])
def test_any_word_part_or_run_can_be_named(tmp_path, line, name, form):
    lid, = small(tmp_path, line)
    assert on_line(tmp_path, REF, lid, name) == nfd(form)
    assert anywhere(tmp_path, name) == nfd(form)


def test_a_run_goes_on_to_the_next_line(tmp_path):
    a, _ = small(tmp_path, "it is in my Chukchee", "Materials, he said.")
    assert on_line(tmp_path, REF, a, "Chukchee Materials") == "Chukchee Materials"


def test_a_capital_and_a_small_letter_are_two_names(tmp_path):
    a, b = small(tmp_path, "Keˊlet came.", "The keˊlet went.")
    assert on_line(tmp_path, REF, a, "Ke'let") == nfd("Keˊlet")
    with pytest.raises(Unnamed):
        on_line(tmp_path, REF, b, "Ke'let")


def test_a_word_the_book_spells_two_ways_has_a_key_for_each():
    for form in (nfd("Čeˊwɪn"), nfd("Čeˊwin")):
        assert anywhere(CHUKCHEE, key_of(form, CHUKCHEE)) == form


def test_a_word_is_named_as_corrected_and_a_misprint_as_printed(tmp_path):
    lid, = small(tmp_path, "the reinder ran home")
    ruled(tmp_path, "misprint", f"{lid} | reinder | reindeer", by="ed")
    assert on_line(tmp_path, REF, lid, "reindeer") == "reindeer"
    with pytest.raises(Unnamed):
        on_line(tmp_path, REF, lid, "reinder")
    assert on_line(tmp_path, REF, lid, "reinder", printed=True) == "reinder"


def test_plain_russian_is_its_own_name():
    assert anywhere(MATERIALS, "медвѣдь") == nfd("медвѣдь")


def test_a_run_is_named_as_a_listing_shows_it():
    """`keyed` leaves plain Russian letters as printed; so may the name copied from it."""
    form = nfd("Ӄо́l ѵм коlа́тје̂")
    shown = keyed(form, MATERIALS)
    assert "ѵм" in shown
    assert anywhere(MATERIALS, shown) == form
    assert anywhere(MATERIALS, key_of(form, MATERIALS)) == form


def test_a_latin_run_in_a_russian_book_is_named_as_it_is_listed():
    for form in ("Natural History", nfd("Uria Brünnichi"), "Nom. Sing"):
        assert anywhere(MATERIALS, keyed(form, MATERIALS)) == form
        assert anywhere(MATERIALS, key_of(form, MATERIALS)) == form


@pytest.mark.parametrize("word, plain", [
    ("Nordenskiöld", True), ("Чукотскій", True), ("don’t", True), ("“a” — b…", True),
    ("Kuluˊči", False), ("Kuvár", False), ("кэlílђу", False), ("Eŋi", False)])
def test_what_counts_as_notation(word, plain):
    assert ordinary(word, CHUKCHEE) is plain
    assert ordinary(word, MATERIALS) is plain


def test_an_unreviewed_page_gives_keys_here_and_none_to_a_page_reader(tmp_path):
    lid, = small(tmp_path, "They came to Uweˊlen in spring.")
    (tmp_path / "config/marks.json").write_text((CHUKCHEE / "config/marks.json").read_text())
    (tmp_path / "llm").mkdir(exist_ok=True)
    (tmp_path / "gt" / "ocr").rename(tmp_path / "llm" / "ocr")
    (tmp_path / "gt" / "ocr").mkdir()
    if not book(tmp_path).refs:
        pytest.fail("the page is not in the text, so the test shows nothing")
    assert on_line(tmp_path, REF, lid, "Uwe'len") == nfd("Uweˊlen")
    assert lookup.index(tmp_path)["by_key"] == {}


@pytest.mark.parametrize("root", [CHUKCHEE, MATERIALS], ids=lambda r: r.name)
def test_no_two_words_of_a_book_share_a_name(root):
    assert {n: f for n, f in names._vocabulary(root).items() if len(f) > 1} == {}


@pytest.mark.parametrize("root", [CHUKCHEE, MATERIALS], ids=lambda r: r.name)
def test_every_ruling_on_a_place_can_be_named_on_its_line(root):
    rows = list(rulings.occurrences(root))
    rows += [(ref_of_line(ln), ln, f) for ln, f in rulings.languages_here(root)]
    assert len(rows) > 20
    bad = []
    for ref, line, form in rows:
        try:
            if on_line(root, ref, line, key_of(form, root)) != nfd(form):
                bad.append((ref, line, form))
        except Unnamed as e:
            bad.append((ref, line, form, str(e)))
    assert bad == []


def test_a_name_may_say_which_copy_on_its_line_it_is():
    line, native = "mz_1-359_l77", nfd("Čauˊču#2")
    assert on_line(CHUKCHEE, "1-359", line, "{Cape Alutorsky#1}") == "Cape Alutorsky#1"
    assert key_of(native, CHUKCHEE) == key_of(nfd("Čauˊču"), CHUKCHEE) + "#2"
    with pytest.raises(Unnamed):
        on_line(CHUKCHEE, "1-359", line, "{Cape Nowhere#1}")


# ------------------------------------------------------------------ prose

LINES = ["the word Kuluˊči and Kereˊtkun’s net", "with ñ, by Nordenskiöld"]


@pytest.mark.parametrize("typed, stored", [
    ("the word {Kulu'c^i} here", "the word Kuluˊči here"),
    ("{Kere'tkun}’s net", "Kereˊtkun’s net"),
    ("{Kere'tkun}'s net", "Kereˊtkun's net"),
    ("by {=Bergström-Łódź}", "by Bergström-Łódź"),
    ("the letter {n~}", "the letter ñ"),
    ("“the {Kulu'c^i} and” {Kulu'c^i}.", "“the Kuluˊči and” Kuluˊči."),
    ("«Чукотскій» and Nordenskiöld don't", "«Чукотскій» and Nordenskiöld don't")])
def test_a_name_in_prose_becomes_the_form(tmp_path, typed, stored):
    small(tmp_path, *LINES)
    e = expand(typed, tmp_path)
    assert (e.text, e.refused) == (nfd(stored), [])


@pytest.mark.parametrize("typed, says", [
    ("the word Kuluˊči", "{Kulu'c^i}"),
    ("the word Kulučˊi", "no book"),
    ("the word Kulu'c^i here", "braces"),
    ("of Kere'tkun.", "braces"),
    ("the word {Kulu'x^i}", "no word"),
    ("the word {?Kulu'c^i}", "reading a page"),
    ("by {=Kulŭči}", "{Kulu'c^i}"),
    ("the {koryak:Kulu'c^i}", "no word"),
    ("a { stray", "brace"),
    ("{{таньга|Kulu}}", "brace")])
def test_a_refusal_says_what_to_write(tmp_path, typed, says):
    small(tmp_path, *LINES)
    e = expand(typed, tmp_path)
    assert says in " ".join(e.refused)
    assert e.text == typed, "nothing is half expanded"


def test_what_is_let_through_unprinted_is_reported(tmp_path):
    small(tmp_path, *LINES)
    assert expand("by {=Bergström-Łódź}", tmp_path).unprinted == [nfd("Bergström-Łódź")]


def test_another_books_form():
    assert expand("the {chukchi:Ta'n*n~i_n} lad", MATERIALS).text == nfd("the Taˊn˙ñɪn lad")


def test_a_case_ending_stays_outside_the_braces():
    key = key_of("Ајӈан̀ва́т", MATERIALS)
    assert expand("{" + key + "}’омъ", MATERIALS).text == nfd("Ајӈан̀ва́т’омъ")


def test_a_printed_word_with_no_key_may_be_typed_exactly():
    assert expand("the м҃ц there", MATERIALS).refused == []
    assert expand("the т҃ц there", MATERIALS).refused != []


def test_a_word_with_brackets_in_it_is_its_own_name_where_the_book_prints_it(tmp_path):
    """The *Materials*' `јӓӄа-(ј)ак` (1-182) has no key, so no ruling could name it."""
    small(tmp_path, "The noun is doubled, keˊlᴇ-(k)eˊlᴇ.")
    word = nfd("keˊlᴇ-(k)eˊlᴇ")
    assert key_of(word, tmp_path) == ""
    assert anywhere(tmp_path, word) == anywhere(tmp_path, f"{{{word}}}") == word
    with pytest.raises(Unnamed):
        anywhere(tmp_path, nfd("keˊlᴇ-(t)eˊlᴇ"))
    with pytest.raises(Unnamed):                    # one that has a key is still named by it
        anywhere(tmp_path, nfd("keˊlᴇ"))


def test_notation_already_stored_there_may_stand(tmp_path):
    small(tmp_path, *LINES)
    assert expand("so Zoˊñɪk is", tmp_path, allowed="old Zoˊñɪk, note").refused == []


def test_an_entity_marker_may_hold_names():
    key = key_of("Ајӈан̀ва́т", MATERIALS)
    e = expand("the {{{" + key + "}|{chukchi:Ta'n*n~i_n}}} lad", MATERIALS, markers=True)
    assert e.refused == []
    assert e.text == nfd("the {{Ајӈан̀ва́т|Taˊn˙ñɪn}} lad")


@pytest.mark.parametrize("root", [CHUKCHEE, MATERIALS], ids=lambda r: r.name)
def test_keyed_prose_comes_back_the_same(root):
    b = book(root)
    lines = [nfd(r["text"]) for ref in b.refs[::3] for r in b.lines(ref)[3:20]
             if r.get("text") and not ordinary(r["text"], root)
             and r["zone"] and not r["text"].rstrip().endswith("-")
             and not r["text"].startswith("-")][:200]
    assert len(lines) > 100
    bad = [(t, keyed(t, root), expand(keyed(t, root), root).refused) for t in lines
           if expand(keyed(t, root), root).text != t]
    assert len(bad) <= len(lines) // 20, bad[:5]
    # What fails is a raw line's: a word the line end cut, which the text has whole.


def test_a_small_cap_typed_as_its_letter_is_told_the_books_word():
    """The likeliest slip of all, and `ɪ` is no ASCII: compared as printed, the two
    spellings share no reduction."""
    from harness.names import _near
    assert _near(unicodedata.normalize("NFD", "Kavraˊlit"), CHUKCHEE) == "Kavra'li_t"


def test_a_footnote_mark_is_no_part_of_the_word_it_hangs_on():
    """A small model met `(peneˊelɪn⁵)` in its listing with every other form in keys, and
    had no key to copy."""
    line = unicodedata.normalize("NFD", "“the ancient one” (peneˊelɪn⁵) or")
    shown = names.keyed(line, CHUKCHEE)
    assert shown == "“the ancient one” ({pene'eli_n}⁵) or"
    back = names.expand(shown, CHUKCHEE)
    assert (back.text, back.refused) == (line, [])
    assert names.expand("peneˊelɪn⁵", CHUKCHEE).refused


@pytest.mark.parametrize("said", [
    "Kere'tkun's net", "Kere'tkun’s", "`Kere'tkun`", "Kere'tkun/x", "'Kere'tkun'",
    "Kere'tkun… and", "<Kere'tkun>", "_Kere'tkun_", "Kere'tkun-like", "two Kere'tkuns"])
def test_a_key_without_braces_is_seen_through_what_hangs_on_it(said):
    (why,) = expand(said, CHUKCHEE).refused
    assert "{Kere'tkun}" in why


def test_english_is_not_taken_for_a_key_without_braces():
    said = ("The men's boats, o'clock, don't, rock-'n'-roll, a/b, 1:2, e.g. the well-known "
            "(see p. 12*), _italic_, the 'old' one's")
    assert expand(said, CHUKCHEE).refused == []


@pytest.mark.parametrize("root", [CHUKCHEE, MATERIALS], ids=lambda r: r.name)
def test_a_line_that_breaks_a_word_may_be_quoted(root):
    """A listing prints the page's lines, so a word broken across two stands in two
    parts, each with its own key; a copied quote holds them. Not a line with a slip of the
    printer's in a native word, which is a word on that line alone (`on_line`)."""
    b = book(root)
    lines = {r["line_id"]: r.get("text") or "" for ref in b.refs for r in b.lines(ref)}
    words = [w for ref in b.refs for bl in b.page(ref)["blocks"] for w in bl["words"]]
    slips = {p[0] for w in words if w.get("sic") and not ordinary(w["sic"], root)
             for p in w["at"]}
    broken = [lines[p[0]] for w in words if len(w["at"]) > 1 and not ordinary(w["text"], root)
              for p in w["at"] if p[0] in lines and p[0] not in slips]
    assert broken
    for said in broken:
        shown = keyed(said, root)
        back = expand(shown, root)
        assert (back.text, back.refused) == (unicodedata.normalize("NFD", said), [])


def test_a_part_of_a_broken_word_is_no_form_of_its_own():
    key, part = next(iter(names._broken(MATERIALS).items()))
    assert expand("{" + key + "}", MATERIALS).text == part
    for field_ in (anywhere, names.form):
        with pytest.raises(Unnamed, match="broken at the end of a line"):
            field_(MATERIALS, key)


def test_modern_russian_yo_is_russian():
    said = unicodedata.normalize("NFD", "пошёл, Ёлка")
    assert ordinary(said, CHUKCHEE) and ordinary(said, MATERIALS)
    assert expand(said, MATERIALS).refused == []
    assert not ordinary(unicodedata.normalize("NFD", "ӓ"), MATERIALS)


def test_a_key_marked_as_a_name_from_elsewhere_is_refused():
    """Stored, a reader would be shown the key."""
    (why,) = expand("so {=ke'let} says", CHUKCHEE).refused
    assert "write {ke'let}" in why
    assert expand("so {=O'Brien} says", CHUKCHEE).refused == []


@pytest.mark.parametrize("typed, key", [("Keˊlet", "Ke'let"), ("keˊlet", "ke'let"),
                                        ("Kélet", "Ke'let"), ("kélet", "ke'let")])
def test_the_hint_names_the_word_in_the_case_it_was_written(typed, key):
    (why,) = expand("{=" + typed + "}", CHUKCHEE).refused
    assert "{" + key + "}" in why
