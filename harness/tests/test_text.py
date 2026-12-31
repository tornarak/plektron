"""The one text: words joined, corrected and accounted for (`docs/text.md`)."""
from __future__ import annotations

import copy

import pytest
from conftest import write_captions

from harness.context import tier1_terms
from harness.detectors import _is_listed
from harness.tests.test_figure_pairing import _fig_alto
from harness.tests.test_generate import lines_at, ruled, stores
from harness.tests.test_lexicon_tokens import nfd
from harness.text import Book, raw_lines, unaccounted

REF = "1-048"


def _page(root, texts, label="MainZone-P"):
    stores(root, REF, [(label, lines_at(texts))])
    return Book(root)


def _words(page, block=0):
    return [w["text"] for w in page["blocks"][block]["words"]]


def test_a_word_cut_by_the_line_is_one_word_that_knows_both_its_places(tmp_path):
    """The book spells `reindeer` whole elsewhere, which is what closes the hyphen."""
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["the reindeer ran home."]))])
    page = _page(tmp_path, ["they drove the rein-", "deer away."]).page(REF)
    assert _words(page) == ["they", "drove", "the", "reindeer", "away."]
    w = page["blocks"][0]["words"][3]
    assert w["join"] == "joined" and [p[2] for p in w["at"]] == ["rein-", "deer"]
    assert unaccounted(page, raw_lines(REF, tmp_path)) == []


@pytest.mark.parametrize("rest, reads", [("3,000 head.", "2,000-3,000"), ("odd head.", "2,000-")])
def test_a_range_of_numbers_cut_at_its_hyphen_is_one(tmp_path, rest, reads):
    page = _page(tmp_path, ["they number 2,000-", rest]).page(REF)
    assert _words(page)[2] == reads
    assert unaccounted(page, raw_lines(REF, tmp_path)) == []


def test_a_hyphen_nobody_can_settle_stays(tmp_path):
    page = _page(tmp_path, ["they drove the zorb-", "quax away."]).page(REF)
    assert "zorb-quax" in _words(page)


def test_a_word_cut_by_the_page_turn_is_on_the_page_it_starts_on(tmp_path):
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["a reindeer. They drove rein-"]))])
    stores(tmp_path, "1-046", [("MainZone-P", lines_at(["one reindeer."]))])
    stores(tmp_path, REF, [("MainZone-Continued", lines_at(["deer away."]))])
    ruled(tmp_path, "page_join", f"{REF} | continues | ", by="ed", note="mid-word")
    book = Book(tmp_path)
    first, second = book.page("1-047"), book.page(REF)
    assert _words(first)[-1] == "reindeer" and first["blocks"][0]["runs_on"]
    assert _words(second) == ["away."] and second["turns"][0]["from"] == "1-047"
    assert unaccounted(first, raw_lines("1-047", tmp_path), raw_lines(REF, tmp_path)) == []
    assert unaccounted(second, raw_lines(REF, tmp_path)) == []


@pytest.mark.parametrize("printed, corrected, reads", [
    ("teh", "the", ["saw", "the", "old", "man."]),
    ("teh old", "theold", ["saw", "theold", "man."]),
    ("old", "o ld", ["saw", "teh", "o", "ld", "man."]),
])
def test_the_text_reads_the_correction_and_keeps_the_print(
        tmp_path, printed, corrected, reads):
    book = _page(tmp_path, ["saw teh old man."])
    line = book.lines(REF)[0]["line_id"]
    ruled(tmp_path, "misprint", f"{line} | {printed} | {corrected}", by="ed")
    page = Book(tmp_path).page(REF)
    assert _words(page) == reads
    assert [w["sic"] for w in page["blocks"][0]["words"] if "sic" in w] == [printed]
    assert unaccounted(page, raw_lines(REF, tmp_path)) == []


def test_a_model_never_corrects_a_native_form(tmp_path):
    book = _page(tmp_path, ["saw qeˊlᴇ there."])
    line = book.lines(REF)[0]["line_id"]
    ruled(tmp_path, "misprint", f"{line} | qeˊlᴇ | qeˊle", by="model:x")
    page = Book(tmp_path).page(REF)
    assert "qeˊlᴇ" in _words(page) and len(page["refused"]) == 1


def test_a_word_ruled_not_native_is_corrected_with_its_ending(tmp_path):
    """The ruling is on the word, `Hälfe`, and the line has it with an ending."""
    book = _page(tmp_path, [nfd("saw Hälfe’s there.")])
    line = book.lines(REF)[0]["line_id"]
    ruled(tmp_path, "language", nfd("Hälfe | none"), by="ed")
    ruled(tmp_path, "misprint", nfd(f"{line} | Hälfe’s | Hälfte’s"), by="ed")
    page = Book(tmp_path).page(REF)
    assert not page["refused"]
    assert nfd("Hälfte’s") in _words(page)


def test_the_check_sees_a_lost_a_doubled_and_a_changed_word(tmp_path):
    """Known-bad pages: a check that passes these would pass anything."""
    good = _page(tmp_path, ["saw the old man."]).page(REF)
    lines = raw_lines(REF, tmp_path)
    assert unaccounted(good, lines) == []
    for spoil in (lambda ws: ws.pop(1), lambda ws: ws.insert(1, ws[1]),
                  lambda ws: ws.reverse(), lambda ws: ws[1].update(text="teh")):
        bad = copy.deepcopy(good)
        spoil(bad["blocks"][0]["words"])
        assert unaccounted(bad, lines)


def test_the_commands_show_the_text_and_fail_on_a_correction_not_applied(
        tmp_path, capsys):
    from harness.cli import main
    line = _page(tmp_path, ["saw teh old man."]).lines(REF)[0]["line_id"]
    root = ["--root", str(tmp_path)]
    assert main(["text", "check", REF, *root]) == 0
    ruled(tmp_path, "misprint", f"{line} | teh | the", by="ed")
    for words in ([], ["--words"]):
        assert main(["text", "show", REF, *words, *root]) == 0
        assert "the" in capsys.readouterr().out
    ruled(tmp_path, "misprint", f"{line} | gone | the", by="ed")
    assert main(["text", "check", REF, *root]) == 1


@pytest.mark.parametrize("label, whole", [("MainZone-Continued", True),
                                          ("MainZone-P", False)])
def test_an_unsettled_turn_joins_a_hyphen_into_a_block_labelled_continued(
        tmp_path, label, whole):
    """No indent measured, no ruling: the hyphen and the editor's label decide (1-152)."""
    stores(tmp_path, "1-046", [("MainZone-P", lines_at(["one reindeer."]))])
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["They drove rein-"]))])
    stores(tmp_path, REF, [(label, lines_at(["deer away."]))])
    assert (_words(Book(tmp_path).page("1-047"))[-1] == "reindeer") is whole


def test_a_changed_line_rebuilds_the_book(tmp_path):
    from harness.text import book
    _page(tmp_path, ["one two."])
    assert _words(book(tmp_path).page(REF)) == ["one", "two."]
    assert book(tmp_path) is book(tmp_path)
    stores(tmp_path, REF, [("MainZone-P", lines_at(["one two three."]))])
    assert _words(book(tmp_path).page(REF)) == ["one", "two", "three."]


@pytest.mark.parametrize("row, whole", [
    (None, "Kereˊt-kun"), ("Kereˊt-kun | close", "Kereˊtkun")])
def test_a_native_word_a_page_turn_cuts_is_one_form_on_the_page_it_starts_on(
        tmp_path, row, whole):
    """No half is offered on either page. A ruling on the word holds for it with an
    English ending, and without one the hyphen stands as printed."""
    stores(tmp_path, "1-046", [("MainZone-P", lines_at(["one reindeer."]))])
    stores(tmp_path, "1-047", [("MainZone-P", lines_at([nfd("known as Kereˊt-")]))])
    stores(tmp_path, REF, [("MainZone-Continued", lines_at([nfd("kun’s helper. Taˊaq")]))])
    ruled(tmp_path, "page_join", f"{REF} | continues | ", by="ed", note="mid-word")
    if row:
        ruled(tmp_path, "hyphen", nfd(row))
    forms = {r: [t["text"] for t in tier1_terms(r, tmp_path, keys=False)]
             for r in ("1-047", REF)}
    assert forms == {"1-047": [nfd(whole)], REF: [nfd("Taˊaq")]}
    assert Book(tmp_path).reached("1-047") == ({nfd("kereˊt-kun")} if row else set())


@pytest.mark.parametrize("first, second, found", [
    ({"Ай"}, {"гынто"}, True), ({"Айгынто"}, set(), True), ({"Ай"}, set(), False)])
def test_a_reader_lists_a_broken_word_whole_or_by_its_halves(first, second, found):
    """1-116: the plain-lettered `Айгынто`, listed as `Ай` and `гынто`."""
    word = {"at": [["l1", 60, "Ай-"], ["l2", 3, "гынто,"]]}
    lists = {None: {"l1": first, "l2": second}}
    assert _is_listed("Айгынто", word, lists, lambda t: t) is found


def test_a_captions_native_word_is_marked_counted_and_broken_words_are_whole(tmp_path):
    """A plate has a caption and no page: its words count, and it is marked too."""
    from harness.detectors import native_corpus_context
    from harness.generate import captions_marked
    _fig_alto(tmp_path, "1-049", [("mz_1-049_001", "GraphicZone", 100, 100, 500, 500),
                                  ("mz_1-049_002", "GraphicZone-FigDesc", 100, 620, 500, 40)])
    write_captions(tmp_path, {
        "1-049|002": nfd("Fig. 1. Village Uñiˊsak, repre-\nsenting it.")})
    cap, = Book(tmp_path).captions("1-049").values()
    assert cap["text"] == nfd("Fig. 1. Village Uñiˊsak, representing it.")
    assert [(r["ref"], r["token"], r["line"][:4]) for r in native_corpus_context(tmp_path)
            ] == [("1-049", nfd("Uñiˊsak"), "fig:")]
    marked, = captions_marked("1-049", tmp_path).values()
    assert marked == nfd('Fig. 1. Village <foreign index="1">Uñiˊsak</foreign>, '
                         "representing it.")


def test_a_token_carrying_a_cut_is_not_a_witness_to_its_own_spelling(tmp_path):
    """A page that broke `Chuk-chee` would otherwise attest `Chuk-chee` and confirm
    every break in it."""
    book = _page(tmp_path, ["of the Chuk-", "chee people"])
    assert book.census == {w: (1, frozenset({REF})) for w in ("of", "the", "people")}


def test_a_word_list_reads_whole_corrected_words_captions_in_and_running_heads_out(tmp_path):
    """`Book.passages`, on a page and on a plate, which has captions and no page."""
    _page(tmp_path, ["the Chuk-", "chee people"])
    _fig_alto(tmp_path, "1-049", [("mz_1-049_002", "GraphicZone-FigDesc", 100, 620, 500, 40)])
    write_captions(tmp_path, {"1-049|002": "A Gondatti sled."})
    book = Book(tmp_path)
    whole, = book.passages(REF)          # closed or not is the dictionaries' to say
    assert whole in ("the Chuk-chee people", "the Chukchee people")
    assert book.passages("1-049") == ["A Gondatti sled."]


@pytest.mark.parametrize("sweep", ["words_pending", "compound_candidates", "dead",
                                   "generate"])
def test_a_sweep_looks_for_a_change_once_and_not_once_a_page(tmp_path, monkeypatch, sweep):
    """Looking takes longer than reading the page: it was half of listing every open word."""
    from harness import rulings, text
    from harness.cli import main
    refs = [f"1-02{n}" for n in range(1, 6)]
    for ref in refs:
        stores(tmp_path, ref, [("MainZone-P", lines_at([nfd("They came to Uweˊlen.")]))])
        _fig_alto(tmp_path, ref, [("g", "GraphicZone", 100, 100, 900, 900),
                                  ("002", "GraphicZone-FigDesc", 100, 1050, 900, 1100)])
        write_captions(tmp_path, {f"{ref}|002": f"Fig. {ref[-1]}. A sled."})
    looks, real = [], text._stamp
    monkeypatch.setattr(text, "_stamp", lambda root: looks.append(root) or real(root))
    if sweep == "generate":
        # The pages fail their check, which is no matter here: they are built.
        main(["tei", "generate", "--all", "--root", str(tmp_path)])
        assert len([*(tmp_path / "tei").glob("*.xml")]) == len(refs)
    else:
        getattr(rulings, sweep)(tmp_path, refs)
    assert len(looks) <= 3, len(looks)


@pytest.mark.parametrize("printed, corrected", [("rien", "rein"), ("riein", "rein")])
def test_whether_a_broken_misprint_is_one_word_is_asked_of_the_correction(
        tmp_path, printed, corrected):
    """`rien-` / `deer`: the book has `reindeer`, never `riendeer`."""
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["the reindeer ran home."]))])
    texts = [f"they drove the {printed}-", "deer away."]
    line = _page(tmp_path, texts).lines(REF)[0]["line_id"]
    assert f"{printed}-deer" in _words(Book(tmp_path).page(REF))
    ruled(tmp_path, "misprint", f"{line} | {printed} | {corrected}", by="model:x")
    book = Book(tmp_path)
    page = book.page(REF)
    w = next(w for w in page["blocks"][0]["words"] if w["text"] == "reindeer")
    assert w["sic"] == f"{printed}deer" and page["refused"] == []
    assert unaccounted(page, raw_lines(REF, tmp_path)) == []
    assert any(f"{printed}deer" in t for _, rows in book.rows(REF)[0] for _, t in rows)


def test_a_corrected_misprint_is_the_books_words_too(tmp_path):
    from harness.rulings import _book_text, unprinted
    line = _page(tmp_path, ["a village on Cape Vezhnev"]).lines(REF)[0]["line_id"]
    ruled(tmp_path, "misprint", f"{line} | Vezhnev | Dezhnev", by="model:x")
    book = _book_text(tmp_path)
    assert not unprinted("village on Cape Dezhnev", book)
    assert not unprinted("village on Cape Vezhnev", book)
    assert unprinted("village on Cape Bezhnev", book)


def test_a_caption_and_a_word_the_book_joins_are_its_words_too(tmp_path):
    """What a phrase under a figure means is printed nowhere else, and a listing shows a
    word cut at a line end whole though the print leaves its hyphen out."""
    from harness.rulings import _book_text, unprinted, unquoted
    _page(tmp_path, ["he said zorb", "quax to them"])
    ruled(tmp_path, "hyphen", "zorbquax | join", by="ed")
    _fig_alto(tmp_path, "1-049", [("mz_1-049_002", "GraphicZone-FigDesc", 100, 620, 500, 40)])
    write_captions(tmp_path, {"1-049|002": nfd("Fig. 1. The cold\nsea-wind (nɪkeˊen).")})
    book = _book_text(tmp_path)
    assert not unprinted("said zorbquax to", book)
    assert not unprinted("cold sea-wind", book)
    assert not unquoted(nfd('"cold sea-wind (nɪkeˊen)"'), nfd("nɪkeˊen"), book)
    assert unprinted("warm sea-wind", book)


def test_a_quote_reads_on_over_a_page_turn(tmp_path):
    """A listing shows a sentence whole, though a running head and the notes stand in it."""
    from harness.rulings import _book_text, unprinted
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["the god is now cal-"])),
                               ("MarginTextZone-Notes", lines_at(["1 See p. 9."], 900))])
    stores(tmp_path, REF, [("MainZone-Continued", lines_at(["led a master."]))])
    ruled(tmp_path, "page_join", f"{REF} | continues | ", by="ed", note="mid-word")
    ruled(tmp_path, "hyphen", "cal-led | close", by="ed")
    assert not unprinted("now called a master", _book_text(tmp_path))


def test_a_misprint_answered_does_not_cut_the_book_into_words_again(tmp_path, monkeypatch):
    """Answered one after another on the screen, each would wait for the whole book."""
    from harness import text
    line = _page(tmp_path, ["teh first of many"]).lines(REF)[0]["line_id"]
    ruled(tmp_path, "misprint", f"{line} | many | mane", by="ed")
    assert _words(text.book(tmp_path).page(REF)) == ["teh", "first", "of", "mane"]
    cut, whole = [], Book._cut
    monkeypatch.setattr(Book, "_cut", lambda self, ref: cut.append(ref) or whole(self, ref))
    for given in ("the", "thee"):
        ruled(tmp_path, "misprint", f"{line} | teh | {given}", by="ed")
        assert _words(text.book(tmp_path).page(REF))[0] == given
    assert cut == []
    # Any other ruling may change where a word ends.
    ruled(tmp_path, "hyphen", "zorb-quax | keep", by="ed")
    text.book(tmp_path).page(REF)
    assert cut == [REF]


def test_a_file_being_written_is_not_one_the_text_is_built_from(tmp_path, monkeypatch):
    """`write_atomic` stages through a `.tmp`, which another thread may rename between the
    listing of the store and the look at the file."""
    from pathlib import Path
    from types import SimpleNamespace

    from harness import text

    store = tmp_path / "gt" / "zones"
    store.mkdir(parents=True)
    (store / "_plate.lst").write_text("chukchi-1-049.xml\n")
    before, scan = text._files(tmp_path), text.os.scandir

    def gone():
        raise FileNotFoundError
    monkeypatch.setattr(text.os, "scandir", lambda at: [
        *scan(at), *([SimpleNamespace(name="_plate.lst.7.tmp", stat=gone)]
                     if Path(at) == store else [])])
    assert text._files(tmp_path) == before


def test_a_text_is_built_from_no_ruling_that_does_not_mark_it_changed(tmp_path, monkeypatch):
    """A book is kept until `_stamps` moves, which looks at these tables and no others: one
    more read for a word would leave the old word standing."""
    from harness import rulings, rulings_db, text

    asked, real = set(), rulings_db.stored
    for m in (rulings_db, rulings):
        monkeypatch.setattr(m, "stored",
                            lambda root, table: (asked.add(table), real(root, table))[1])
    b = _page(tmp_path, [nfd("They came to Uweˊlen, where keˊlat stood."), "They ran."])
    assert b.page(REF) and list(b.streams())
    assert asked <= {*text.CUT_BY, "misprint", "language"}


def test_a_ruling_on_a_language_leaves_the_text_and_is_read_at_once(tmp_path):
    from harness import rulings, text

    _page(tmp_path, [nfd("They came to Uweˊlen, where keˊlat stood.")])
    b, before = text.book(tmp_path), text._stamp(tmp_path)
    ruled(tmp_path, "language", nfd("keˊlat | ckt"))
    assert text._stamp(tmp_path) == before and text.book(tmp_path) is b
    assert b.languages[nfd("keˊlat")][0] == "ckt"
    ruled(tmp_path, "language", nfd(f"Uweˊlen | {rulings.NOT_FOREIGN}"))
    assert text._stamp(tmp_path) != before


def test_what_the_book_prints_anywhere_follows_a_correction(tmp_path):
    """The list is kept with the book, and a correction is made without cutting it again."""
    from harness import text
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["the riendeer ran home."]))])
    assert text.book(tmp_path).everything == ["the riendeer ran home."]
    line = text.book(tmp_path).lines("1-021")[0]["line_id"]
    ruled(tmp_path, "misprint", f"{line} | riendeer | reindeer", by="ed")
    assert text.book(tmp_path).everything == ["the reindeer ran home."]


def test_many_threads_may_write_one_file_at_once(tmp_path):
    """A page asks the server for thirty pictures together, and each may keep the same file."""
    from concurrent.futures import ThreadPoolExecutor

    from harness.atomic import write_atomic
    p = tmp_path / "kept.json"
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: write_atomic(p, f"{n}" * 50_000), range(200)))
    assert len(set(p.read_text())) <= 3 and not list(tmp_path.glob("*.tmp"))


def test_what_is_gathered_is_gathered_once_however_many_ask(tmp_path, monkeypatch):
    import time
    from concurrent.futures import ThreadPoolExecutor

    from harness import kept, text
    monkeypatch.setattr(text, "_stamp", lambda root: "s")
    ran = []

    def compute():
        ran.append(1)
        time.sleep(.05)
        return ["x"]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda _: kept.gathered(tmp_path, "k.json", "g", "s", "l", compute),
                            range(16)))
    assert got == [["x"]] * 16 and len(ran) == 1


def test_how_the_book_spells_its_words_outlives_the_process(tmp_path, monkeypatch):
    """One hyphen in one caption asks it of every page, so a page of the reading view waited
    for the whole book after each start."""
    from harness import text
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["the reindeer ran home."]))])
    _page(tmp_path, ["they drove the rein-", "deer away."])
    first = text.book(tmp_path).census
    assert first["reindeer"] == (1, frozenset({"1-047"}))

    counted, real = [], Book._count
    monkeypatch.setattr(Book, "_count", lambda self: counted.append(1) or real(self))
    _forget(monkeypatch)
    assert text.book(tmp_path).census == first and counted == []

    # A page read again, and then a ruling on where a word ends: each is counted afresh.
    stores(tmp_path, "1-047", [("MainZone-P", lines_at(["the walrus swam home."]))])
    assert "reindeer" not in text.book(tmp_path).census and len(counted) == 1
    ruled(tmp_path, "hyphen", "rein-deer | keep", by="ed")
    assert text.book(tmp_path).census and len(counted) == 2


def test_a_book_opened_before_a_page_changed_leaves_no_old_count_behind(tmp_path, monkeypatch):
    """A long run holds its book. What it counts is kept as that book's, not as today's."""
    from harness import text
    _page(tmp_path, ["the reindeer ran home."])
    old = text.book(tmp_path)
    old.lines(REF)
    stores(tmp_path, REF, [("MainZone-P", lines_at(["the walrus swam home."]))])
    assert "reindeer" in old.census
    _forget(monkeypatch)
    assert "walrus" in text.book(tmp_path).census


def _forget(monkeypatch):
    """As a process just started: nothing kept but on disk."""
    from harness import kept, text
    monkeypatch.setattr(text, "_BOOKS", {})
    monkeypatch.setattr(kept, "_HERE", {})


def test_a_word_broken_over_a_row_of_gloss_goes_on_in_the_next_native_row(tmp_path, monkeypatch):
    """What stands in small type between the two rows is no part of the word (*The Eskimo of
    Siberia*, 1-040, where `unaˊ-` took the first word of its gloss)."""
    from harness import text
    ids = []

    def native(root, ref):
        from harness.lines import page_lines
        from harness.readings import text_source
        ids[:] = [r["line_id"] for r in page_lines(text_source(ref, root)[0], root, ref=ref)]
        return frozenset(ids[::2])
    monkeypatch.setattr(text, "native_rows", native)
    page = _page(tmp_path, ["kiyu una-", "this neck", "nuk tawa", "one here"],
                 label="MainZone-Other").page(REF)
    assert _words(page) == ["kiyu", "una-nuk", "this", "neck", "tawa", "one", "here"]
    assert [bool(w.get("gloss")) for w in page["blocks"][0]["words"]] == [
        False, False, True, True, False, True, True]


def test_a_notes_mark_inside_a_word_ends_the_form_it_hangs_on(tmp_path):
    """*The Eskimo of Siberia*, 1-031, `taˊṛu³-ñuk`: the note is on `taˊṛu`."""
    from harness.context import tier1_terms
    _page(tmp_path, [nfd("Kinaˊwa taˊṛu³-ñuk tana,")])
    assert [t["text"] for t in tier1_terms(REF, tmp_path, keys=False)] == [
        nfd("Kinaˊwa"), nfd("taˊṛu"), nfd("-ñuk")]

