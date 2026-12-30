"""The book set by Typst, numbered and read back (`harness/pdf/press.py`, `book.typ`)."""
from __future__ import annotations

import copy
import subprocess
import unicodedata
from itertools import pairwise

import pymupdf
import pytest
from PIL import Image

from harness.epub.make import Unequipped
from harness.pdf import press
from harness.pdf.press import Held, overlaid

COLOURS = {"a": "#076b28", "people": "#076b28", "word": "#b8104e"}


def _run(words, to="", cls="", face=""):
    return [to, cls, [[words, face]]]


def _line(words, y=200, how="full", w=380, runs=None) -> dict:
    return {"x": 116, "y": y, "w": w, "size": 13.6, "how": how, "kind": "body",
            "runs": runs or [_run(words)]}


def _leaf(ref, *lines, **more) -> dict:
    return {"ref": ref, "kind": "text", "ids": [], "starts": [], "over": [],
            "left": 116, "right": 496, "rule": None, "shown": [], "marks": None,
            "lines": list(lines)} | more


def _el(t, *k, c=(), **more) -> dict:
    return {"t": t, "c": list(c), "k": list(k)} | more


def _group(kind, over, *nodes) -> dict:
    return {"kind": kind, "over": over, "parts": [{"id": n["id"], "node": n, "starts": s} for n, s in nodes]}


def _book(*leaves, back=(), after=18) -> dict:
    title = _el("section", _el("h1", "The Chukchee"), _el("p", "Waldemar Bogoras", c=["author"]),
                c=["title"], id="title")
    colophon = _el("section", _el("h1", "About this edition"), _el("p", "Set in Brill."),
                   c=["about"], id="about")
    return {"about": {"title": "The Chukchee", "author": "Waldemar Bogoras", "lang": "en",
                      "description": "Memoirs", "modified": "2026-12-27T10:00:00Z"},
            "colours": COLOURS, "after": after, "leaves": list(leaves), "back": list(back),
            "front": [_group("title", "", (title, [[1, "Title page"]])),
                      _group("about", "", (colophon, [[1, "About this edition"]]))]}


@pytest.fixture(scope="module")
def typeset(tmp_path_factory):
    pytest.importorskip("typst")
    try:
        press.font()
    except Unequipped:
        pytest.skip("no Brill here")

    def made(book, folder=None) -> press.Set:
        return press.typeset(book, folder or tmp_path_factory.mktemp("book"))
    return made


def _held(made, ref, *words) -> Held:
    at = made.pages[f"leaf-{ref}"]
    return Held(ref, at, at + 1, list(words))


def _texts(data: bytes) -> list[str]:
    with pymupdf.open(stream=data) as doc:
        return [" ".join(p.get_text(flags=0).split()) for p in doc]


def _plain(*pages: str) -> bytes:
    doc = pymupdf.open()
    for words in pages:
        doc.new_page().insert_text((72, 72), words)
    return doc.tobytes()


def test_a_dotted_letter_survives(typeset):
    made = typeset(_book(_leaf("1-044", _line("Attɪˊg̣ɪtkɪ"))))
    assert press.faults(made.pdf, [_held(made, "1-044", "Attɪˊg̣ɪtkɪ")]) == []


def test_a_lowered_dot_is_read_once_and_stands_as_low_as_the_faces_own(typeset, tmp_path):
    typst = pytest.importorskip("typst")
    (tmp_path / "x.typ").write_text('#set page(width: 612pt, height: 200pt, margin: 100pt)\n'
                                    '#set text(font: "Brill", size: 13.6pt)\nag\u0323a')
    made = typeset(_book(_leaf("1-044", _line("ag\u0323a", how=""))))

    def lowest(data, page) -> float:
        """How far under the baseline the ink goes."""
        with pymupdf.open(stream=data) as doc:
            base = doc[page].get_text("rawdict")["blocks"][0]["lines"][0]["spans"][0]["origin"][1]
            pix = doc[page].get_pixmap(dpi=288, colorspace="gray")
            rows = [y for y in range(pix.height)
                    if min(pix.samples[y * pix.stride:(y + 1) * pix.stride]) < 128]
            return rows[-1] / 4 - base
    assert _texts(made.pdf)[2] == "ag\u0323a"
    own = typst.compile(tmp_path / "x.typ", font_paths=[press.font().parent])
    assert lowest(made.pdf, 2) == pytest.approx(lowest(own, 0), abs=.4)


def test_a_lost_dot_is_a_fault_that_names_its_page(typeset):
    made = typeset(_book(_leaf("1-044", _line("Attɪˊgɪtkɪ"))))
    fault, = press.faults(made.pdf, [_held(made, "1-044", "Attɪˊg̣ɪtkɪ")])
    assert "1-044" in fault and "Attɪˊg̣ɪtkɪ" in fault


def test_a_line_on_the_wrong_page_is_a_fault():
    data = _plain("He came.", "He left.")
    assert press.faults(data, [Held("1-044", 0, 1, ["He came."]),
                               Held("1-045", 1, 2, ["He left."])]) == []
    assert len(press.faults(data, [Held("1-045", 1, 2, ["He came."])])) == 1


def test_a_paragraph_over_a_page_turn_is_read_past_what_stands_over_the_page():
    data = _plain("LEXICON. 7\nHe came to", "LEXICON. 8\n62 villages.")
    held = ["He came to 62 villages."]
    assert press.faults(data, [Held("lexicon", 0, 2, held, "Lexicon")]) == []
    assert len(press.faults(data, [Held("lexicon", 0, 2, held)])) == 1


def test_small_letters_and_line_end_hyphens_read_back_as_the_words():
    data = _plain("stages of devel-opment.")
    assert press.faults(data, [Held("1-044", 0, 1, ["STAGES OF DEVEL-", "OPMENT."])]) == []


def _spans(data, page) -> list[dict]:
    with pymupdf.open(stream=data) as doc:
        return [s for b in doc[page].get_text("dict")["blocks"] for ln in b.get("lines", [])
                for s in ln["spans"] if s["text"].strip()]


def test_a_full_line_ends_at_the_measure_and_stands_on_its_baseline(typeset):
    made = typeset(_book(_leaf("1-044", _line(
        "He came to the village with all of his reindeer and his dogs", w=400))))
    spans = _spans(made.pdf, made.pages["leaf-1-044"])
    assert max(s["bbox"][2] for s in spans) == pytest.approx(516, abs=1.5)
    assert spans[0]["origin"] == (pytest.approx(116, abs=.1), pytest.approx(200, abs=.1))


def test_lines_drawn_together_are_told(typeset):
    long = "a line of far too many words for the room it is given here, and more"
    made = typeset(_book(_leaf("1-044", _line(long, w=300)), _leaf("1-045", _line("Attɪˊg̣ɪtkɪ"))))
    (leaf, by, words), = made.tight
    assert leaf == "1-044" and by < -.02 and words.startswith("a line of")
    with pymupdf.open(stream=made.pdf) as doc:
        assert len(doc) == 4


def test_every_font_in_the_file_is_brill(typeset):
    made = typeset(_book(_leaf("1-044", _line("", runs=[
        _run("Attɪˊg̣ɪtkɪ "), _run("Phoca", face="it"), _run("small", face="sc")]))))
    assert {f.rpartition("+")[2].partition("-")[0] for f in press.fonts(made.pdf)} == {"Brill"}


def test_a_character_brill_has_not_is_refused_on_a_leaf(typeset):
    with pytest.raises(ValueError, match="1-044.*U\\+3042"):
        typeset(_book(_leaf("1-044", _line("a \u3042"))))


def test_the_editions_own_words_may_want_another_face(typeset):
    """The title of a Japanese film, in a notice."""
    note = _el("section", _el("h1", "Films"), _el("p", "Named \u3042\u3044."), id="notice.films")
    try:
        made = typeset(_book(back=[_group("annotations", "Notices", (note, []))]))
    except ValueError as e:
        pytest.skip(str(e))
    assert "Named \u3042\u3044." in _texts(made.pdf)[made.pages["notice.films"]]
    with pytest.raises(ValueError, match="U\\+0378"):
        typeset(_book(back=[_group("annotations", "Notices", (
            _el("section", _el("p", "\u0378"), id="n"), []))]))


def test_a_link_to_nothing_is_refused_by_name(typeset):
    with pytest.raises(ValueError, match="person.x"):
        typeset(_book(_leaf("1-044", _line("", runs=[_run("He", "#person.x", "people")]))))


def test_a_link_leads_to_the_page_its_id_is_on(typeset):
    made = typeset(_book(
        _leaf("1-044", _line("", runs=[_run("a word", "#word-x", "word")])),
        _leaf("1-045", _line("x"), ids=["word-x"])))
    with pymupdf.open(stream=made.pdf) as doc:
        link, = doc[made.pages["leaf-1-044"]].get_links()
        assert link["page"] == made.pages["leaf-1-045"]


ENTRY = _el("section", _el("h1", "Lexicon"), *(
    _el("div", _el("p", _el("b", f"word{i}"), " — ", _el("a", "p. 16", c=["xref"],
                                                        to="#leaf-1-044"), c=["pages"]),
        c=["entry"], id=f"word-{i}") for i in range(300)), c=["lexicon"], id="lexicon-1")
NOTICE = _el("section", _el("h1", "Souls"), _el("p", "At length. ", _el("i", "Quite."),
                                               " https://example.org/a_b#c [x] $y$"),
             _el("ul", _el("li", "One"), _el("li", "Two"), c=["list"]), c=["notice"],
             id="notice.souls")


@pytest.fixture(scope="module")
def whole(typeset):
    return typeset(_book(
        _leaf("1-001", kind="blank"), _leaf("1-044", _line("x"), starts=[[1, "I. Names"]],
              marks={"x": 505, "y": 190, "said": [["Notice: Souls", "#notice.souls"]]}),
        _leaf("1-045", _line("y"), starts=[[2, "Habitat"]]),
        back=[_group("annotations", "Notices and supplements",
                     (NOTICE, [[1, "Notices and supplements"], [2, "Souls"]])),
              _group("lexicon", "Lexicon", (ENTRY, [[1, "Lexicon"]]))]))


def test_the_front_and_the_back_are_whole_and_apart_from_the_leaves(whole):
    pages = _texts(whole.pdf)
    assert "The Chukchee" in pages[0] and "About this edition" in pages[1]
    assert "About this edition" not in pages[0] and "Bogoras" not in pages[1]
    back = " ".join(pages[whole.pages["notice.souls"]:])
    assert "https://example.org/a_b#c [x] $y$" in back
    assert [f"word{i} " in back for i in range(300)] == [True] * 300


def test_the_back_pages_are_numbered_on_and_a_mark_names_its_page(whole):
    pages = _texts(whole.pdf)
    assert "◇ Notice: Souls, p. 18" in pages[whole.pages["leaf-1-044"]]
    assert pages[whole.pages["notice.souls"]].startswith("NOTICES AND SUPPLEMENTS. 18")
    assert "LEXICON. 19" in pages[whole.pages["lexicon-1"]]


def test_the_bookmarks_and_the_metadata_are_the_files_own(whole):
    with pymupdf.open(stream=whole.pdf) as doc:
        assert [(level, name) for level, name, _ in doc.get_toc()] == [
            (1, "Title page"), (1, "About this edition"), (1, "I. Names"), (2, "Habitat"),
            (1, "Notices and supplements"), (2, "Souls"), (1, "Lexicon")]
        assert [p for _, _, p in doc.get_toc()][2] == whole.pages["leaf-1-044"] + 1
        assert (doc.metadata["title"], doc.metadata["author"]) == (
            "The Chukchee", "Waldemar Bogoras")
        assert "Chrome" not in doc.metadata["creator"]


def test_a_page_is_called_what_the_print_calls_it(whole):
    data = press.numbered(whole.pdf, whole.pages, [
        ("title", "Title page"), ("about", "About this edition"), ("leaf-1-001", "vi"),
        ("leaf-1-044", "16"), ("leaf-1-045", "17"), ("notice.souls", "18")])
    with pymupdf.open(stream=data) as doc:
        assert [doc[i].get_label() for i in range(7)] == [
            "Title page", "About this edition", "vi", "16", "17", "18", "19"]
        assert doc.metadata["title"] == "The Chukchee" and len(doc.get_toc()) == 7


def _list(**more) -> dict:
    return {"ref": "1-007", "kind": "list", "list": "contents", "ids": [], "starts": [],
            "over": [], "title": "CONTENTS.", "foot": "[v]", "body": []} | more


def _row(kind, *cells, deep=None) -> dict:
    return {"row": kind, "deep": deep, "cells": [[c, r] for c, r in cells]}


def test_a_linked_word_in_a_list_is_read_back_in_its_place(typeset):
    row = _row("pic", ("n", [_run("1.")]), ("t", [
        _run("Village "), _run("Uñiˊsak", "#leaf-1-007", "word"), _run("; Street in it")]),
        ("p", [_run("29")]))
    made = typeset(_book(_list(list="illustrations", body=[row], plates=[row])))
    assert press.faults(made.pdf, [_held(made, "1-007", "Village Uñiˊsak; Street in it")]) == []


def _boxes(data, page, word) -> list:
    with pymupdf.open(stream=data) as doc:
        return doc[page].search_for(word)


def test_what_stands_over_a_page_is_at_its_left_its_middle_and_its_right(typeset):
    over = [{"at": at, "y": 92, "size": size, "words": words, "face": ""} for at, size, words in (
        ("left", 12, "306"), ("middle", 9, "BOGORAS"), ("right", 8.5, "Spirits"))]
    made = typeset(_book(_leaf("1-044", _line("x"), over=over)))
    at, = _boxes(made.pdf, 2, "306")
    mid, = _boxes(made.pdf, 2, "BOGORAS")
    end, = _boxes(made.pdf, 2, "Spirits")
    assert (at.x0, end.x1) == (pytest.approx(116, abs=1), pytest.approx(496, abs=1))
    assert (mid.x0 + mid.x1) / 2 == pytest.approx(306, abs=1)


def test_the_figures_fill_two_columns(typeset):
    rows = [_row("pic", ("n", [_run(f"{i}.")]), ("t", [_run(f"Entry{i}x of the list")]),
                 ("p", [_run(str(i))])) for i in range(60)]
    made = typeset(_book(_list(list="illustrations", body=rows, plates=rows[:2])))
    first, last = (_boxes(made.pdf, 2, f"Entry{i}x")[0] for i in (3, 58))
    assert first.x0 < 200 and last.x0 > 306
    assert abs(first.y0 - _boxes(made.pdf, 2, "Entry35x")[0].y0) < 80


@pytest.mark.parametrize("kind", ["contents", "illustrations"])
def test_a_long_list_stays_on_its_page_whole(typeset, kind):
    rows = [_row("top" if kind == "contents" else "pic", ("n", [_run(f"{i}.")]),
                 ("t", [_run(f"Entry{i} of the list, with a title that has some length to it")]),
                 ("p", [_run(str(i))]), deep=i % 3) for i in range(70)]
    made = typeset(_book(_list(list=kind, body=rows, plates=rows[:4])))
    with pymupdf.open(stream=made.pdf) as doc:
        assert len(doc) == 3
        page = doc[2]
        assert max(b[3] for b in page.get_text("blocks")) < 800
    assert press.faults(made.pdf, [_held(made, "1-007", *(
        f"Entry{i} of" for i in range(70)))]) == []


def test_a_photograph_goes_in_as_it_is(typeset, tmp_path):
    Image.effect_noise((400, 200), 60).convert("L").save(tmp_path / "a.jpg", quality=80)
    size = (tmp_path / "a.jpg").stat().st_size
    shown = {"picture": "a.jpg", "alt": "", "x": 120, "y": 100, "w": 200, "h": 100, "turn": 0}
    bare = len(typeset(_book(_leaf("1-044", _line("x")))).pdf)
    made = typeset(_book(_leaf("1-044", _line("x"), shown=[shown, shown])), tmp_path)
    assert len(made.pdf) - bare < size * 1.2


def test_what_a_picture_shows_may_have_a_letter_the_typeface_lacks(typeset, tmp_path):
    """It is read out and never drawn."""
    Image.new("1", (400, 200)).save(tmp_path / "b.png")
    shown = {"picture": "b.png", "alt": "A \u25b3 over a \u25cf.", "x": 200, "y": 300, "w": 200,
             "h": 100, "turn": 0}
    assert typeset(_book(_leaf("1-044", _line("x"), shown=[shown])), tmp_path).pdf
    with pytest.raises(ValueError, match="no letter for \u25b3"):
        typeset(_book(_leaf("1-044", _line("\u25b3"))), tmp_path)


def test_a_caption_and_a_sideways_picture_stand_in_their_boxes(typeset, tmp_path):
    Image.new("1", (400, 200)).save(tmp_path / "b.png")
    turned = {"picture": "b.png", "alt": "", "x": 200, "y": 300, "w": 200, "h": 100, "turn": -90}
    cap = {"caption": [[_run("Fig. 3. Cake of Brick-")], [_run("Tea. Length, 24 cm.")]],
           "x": 120, "y": 500, "w": 120, "h": 24, "turn": 0}
    made = typeset(_book(_leaf("1-044", _line("x"), shown=[turned, cap])), tmp_path)
    with pymupdf.open(stream=made.pdf) as doc:
        page = doc[2]
        at = pymupdf.Rect(page.get_image_info()[0]["bbox"])
        assert (at.width, at.height) == (pytest.approx(100, abs=1), pytest.approx(200, abs=1))
        words = page.search_for("Brick")[0]
        assert 495 < words.y0 < words.y1 < 530


def test_a_sideways_picture_longer_than_the_page_is_wide_stands_in_its_place(typeset, tmp_path):
    pix = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 70, 40))
    pix.clear_with(90)
    pix.save(tmp_path / "wide.png")
    x, y, w, h = -52, 200, 716, 430
    made = typeset(_book(_leaf("1-044", _line("x"), shown=[
        {"picture": "wide.png", "alt": "", "x": x, "y": y, "w": w, "h": h, "turn": -90}])), tmp_path)
    with pymupdf.open(stream=made.pdf) as doc:
        box = pymupdf.Rect(doc[2].get_image_info()[0]["bbox"])
    assert ((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2) == pytest.approx(
        (x + w / 2, y + h / 2), abs=1)


def test_a_caption_with_a_list_under_it_keeps_to_its_box(typeset):
    """Fig. 213: a title, and what is on the figure in two columns."""
    cap = {"caption": [[_run("Fig. 213. Directions.")],
                       *([_run(f"wind{i}y (“it is so”)")] for i in range(25))],
           "x": 116, "y": 400, "w": 380, "h": 160, "turn": 0}
    made = typeset(_book(_leaf("1-044", _line("x"), shown=[cap])))
    first, last = (_boxes(made.pdf, 2, f"wind{i}y")[0] for i in (0, 24))
    assert 395 < first.y0 and last.y1 < 575
    assert first.x0 < 200 and last.x0 > 290
    assert made and press.faults(made.pdf, [_held(made, "1-044", *(
        f"wind{i}y (“it is so”)" for i in range(25)))]) == []


def test_a_caption_with_two_uneven_words_under_it_breaks_neither(typeset):
    """Fig. 228: the one at the right is too long for half the width."""
    long = "ginonhupu angaihin (“from the open sea-wind, which is cold”)."
    cap = {"caption": [[_run("Fig. 228. Winds.")], [_run("qiti (“cold”).")], [_run(long)]],
           "x": 156, "y": 400, "w": 300, "h": 24, "turn": 0}
    made = typeset(_book(_leaf("1-044", _line("x"), shown=[cap])))
    title, = _boxes(made.pdf, 2, "Winds.")
    left, = _boxes(made.pdf, 2, "qiti")
    right, = _boxes(made.pdf, 2, long)
    assert left.y0 == pytest.approx(right.y0, abs=.5) and title.y1 < right.y1 - 5


@pytest.mark.parametrize(("lines", "tall"), [(3, 24), (3, 20), (13, 73), (25, 150)])
def test_no_line_of_a_caption_is_over_another(typeset, lines, tall):
    """p. 304: the last line of a full column was pushed up over the one before it."""
    cap = {"caption": [[_run(f"word{n:02} (“dawn”).")] for n in range(lines)],
           "x": 156, "y": 300, "w": 300, "h": tall, "turn": 0}
    made = typeset(_book(_leaf("1-044", _line("x"), shown=[cap])))
    rows = sorted({round(_boxes(made.pdf, 2, f"word{n:02}")[0].y0, 1) for n in range(lines)})
    steps = [b - a for a, b in pairwise(rows)]
    assert min(steps) == pytest.approx(max(steps), abs=.3)
    assert overlaid(made.pdf) == []


def test_a_caption_of_two_lines_keeps_off_the_text_beside_it(typeset):
    """p. 315: its box is drawn a little into the text."""
    cap = {"caption": [[_run("Fig. 221. Chukchee Sketch, representing Luck-giving Being")],
                       [_run("in the Form of a Raven.")]],
           "x": 284, "y": 270, "w": 236, "h": 25, "turn": 0}
    made = typeset(_book(_leaf("1-044", _line("x"), shown=[cap])))
    assert _boxes(made.pdf, 2, "Fig.")[0].x0 >= 286.5
    assert _boxes(made.pdf, 2, "Being")[0].x1 <= 517.5


def test_words_over_words_are_told(typeset):
    made = typeset(_book(_leaf("1-044", _line("The first line."), _line("The second line.", y=204),
                               _line("The third line.", y=230))))
    faults = overlaid(made.pdf)
    assert faults and all(f.startswith("page 3 ") and "third" not in f for f in faults)


def test_a_line_may_end_at_the_right(typeset):
    made = typeset(_book(_leaf("1-044", _line("2 red foxes.", how="right"))))
    box, = _boxes(made.pdf, 2, "2 red foxes.")
    line = _line("x")
    assert box.x1 == pytest.approx(line["x"] + line["w"], abs=1)


def test_no_font_is_refused_by_name(monkeypatch):
    def match(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 0, "DejaVu Sans|/usr/share/DejaVuSans.ttf", "")
    monkeypatch.setattr(press.subprocess, "run", match)
    with pytest.raises(Unequipped, match="Brill.*brill.com/brill-typeface"):
        press.font()


def test_what_is_set_is_left_as_it_was(typeset):
    book = _book(_leaf("1-044", _line("x")))
    was = copy.deepcopy(book)
    typeset(book)
    assert book == was


@pytest.mark.parametrize("words", ["Е\u0301рго", "ӓ\u0302\u0301м ора\u0301w", "Ага\u0301 а\u0302\u0301",
                                   "а\u0308\u0301м ора\u0301w е\u0301н"])
def test_a_letter_with_its_accents_is_read_once(typeset, tmp_path, words):
    book = _book(_leaf("1-044", _line(words, how=""))) | {"face": "Charis SIL"}
    made = typeset(book)
    (tmp_path / "a.pdf").write_bytes(made.pdf)
    said = subprocess.run(["pdftotext", "-f", "3", "-l", "3", tmp_path / "a.pdf", "-"],
                          capture_output=True, text=True, check=True).stdout
    assert unicodedata.normalize("NFD", said).split() == unicodedata.normalize("NFD", words).split()
    assert not press.faults(made.pdf, [press.Held("1-044", 2, 3, [words])])


def test_a_lost_accent_is_still_a_fault(typeset):
    book = _book(_leaf("1-044", _line("ора\u0301w", how=""))) | {"face": "Charis SIL"}
    assert press.faults(typeset(book).pdf, [press.Held("1-044", 2, 3, ["ора\u0301\u0302w"])])
    assert press.faults(typeset(book).pdf, [press.Held("1-044", 2, 3, ["ораw"])])


def test_a_glyph_is_found_however_its_number_is_written():
    shown = rb" 9 Tf 1 0 0 -1 0 0 Tm[<0097>67.38(\000w)-8(\000\)\000\177)]TJ"
    assert press._glyphs(shown) == [0x97, 0x77, 0x29, 0x7f]


def _english(blocks, foot: float = 760) -> dict:
    return {"kind": "english", "ref": "en-1-044", "ids": [], "starts": [], "over": [],
            "left": 106, "right": 468, "top": 98, "foot": foot, "node": {
                "t": "div", "c": [], "k": [{"t": t, "c": [], "k": [words]} | (
                    {"y": y} if y else {}) for t, words, y in blocks]}}


def _baselines(made) -> dict[str, float]:
    with pymupdf.open(stream=made.pdf) as doc:
        return {ln["spans"][0]["text"].strip(): round(ln["spans"][0]["origin"][1], 1)
                for b in doc[2].get_text("dict", flags=0)["blocks"] for ln in b["lines"]}


def test_an_english_heading_stands_level_with_the_one_opposite(typeset):
    said = _baselines(typeset(_book(_english([
        ("h2", "One", 150), ("p", "Some words.", 0), ("h2", "Two", 400), ("h2", "Three", 405),
        ("p", "More words.", 0)]))))
    assert abs(said["One"] - 150) < .3 and abs(said["Two"] - 400) < .3
    # Nearer than two headings can stand: the second is under the first.
    assert 412 < said["Three"] < 425 < said["More words."]


def test_an_english_heading_goes_up_when_what_follows_has_no_room(typeset):
    made = typeset(_book(_english([("p", "Some words.", 0), ("h2", "Two", 300)] + [
        ("p", f"Line {i}.", 0) for i in range(8)], foot=330)))
    said = _baselines(made)
    assert not made.full and not made.small
    assert said["Some words."] < said["Two"] < 300 and said["Line 7."] <= 330


def test_a_title_leaf_has_each_line_where_it_is_told(typeset):
    leaf = {"kind": "title", "ref": "1-044", "ids": [], "starts": [], "over": [], "rows": [
        {"y": 100, "size": 20, "words": "THE BOOK"}, {"y": 120},
        {"y": 300, "size": 7, "columns": [["one", "two"], ["un", "deux"]]}]}
    made = typeset(_book(leaf))
    said = _baselines(made)
    assert abs(said["THE BOOK"] - 100) < .3 and abs(said["one"] - 300) < .3 < said["two"] - said["one"]
    assert said["un"] == said["one"]


def test_a_book_with_its_english_opens_two_pages_at_a_time(typeset):
    made = typeset(_book(_leaf("1-044", _line("a", how=""))))
    names = [("title", "Title page"), ("leaf-1-044", "44")]
    for facing, layout in ((True, "TwoPageRight"), (False, "SinglePage")):
        with pymupdf.open(stream=press.numbered(made.pdf, made.pages, names, facing)) as doc:
            assert doc.pagelayout == layout


def test_talk_runs_on_where_a_page_has_no_room_for_it(typeset):
    """1-260: a word to a line, which the print sets one after another with a dash between."""
    def set_out(n):
        talk = [("p", f"“Said {i}.”", None) for i in range(n)]
        made = typeset(_book(_english([*talk, ("p", "He went.", None)])))
        return " ".join(_texts(made.pdf)), made.full
    text, full = set_out(70)
    assert "“Said 3.” — “Said 4.”" in text and "— He went" not in text and not full
    assert "—" not in set_out(9)[0]


def test_a_page_too_long_even_so_is_told(typeset):
    made = typeset(_book(_english([("p", "word " * 90, None)] * 24)))
    assert [ref for ref, _ in made.full] == ["en-1-044"]


def test_the_names_of_two_columns_stand_side_by_side(typeset):
    leaf = _english([("p", "Before.", None)])
    cell = [{"t": "th", "c": [], "k": [w]} for w in ("In the one.", "In the other.")]
    leaf["node"]["k"].append({"t": "table", "c": [], "k": [{"t": "tr", "c": [], "k": cell}]})
    made = typeset(_book(leaf))
    with pymupdf.open(stream=made.pdf) as doc:
        at = {w: doc[2].search_for(w)[0] for w in ("In the one.", "In the other.")}
    assert abs(at["In the one."].y0 - at["In the other."].y0) < .5
    assert at["In the other."].x0 - at["In the one."].x1 > 40


def test_two_columns_of_a_document_keep_apart(typeset):
    leaf = _english([("p", "Before.", None)])
    cell = [{"t": "td", "c": [], "k": [f"{w} " * n]} for w, n in (("one", 60), ("two", 90))]
    leaf["node"]["k"].append({"t": "div", "c": ["foot"], "k": [{"t": "tr", "c": [], "k": cell}]})
    with pymupdf.open(stream=typeset(_book(leaf)).pdf) as doc:
        left, right = (doc[2].search_for(w) for w in ("one", "two"))
    assert min(r.x0 for r in right) - max(r.x1 for r in left) > 8
    assert abs(min(r.y0 for r in right) - min(r.y0 for r in left)) < .5


def test_no_word_of_the_books_name_is_broken(typeset):
    made = _book(_leaf("1-044", _line("a", how="")))
    long = "Materials for the Study of the Chukchi Language and Folklore, Collected in the Kolyma District"
    made["front"][0]["parts"][0]["node"]["k"].insert(1, _el("p", long, c=["also"]))
    assert "Folklore" in _texts(typeset(made | {"face": "Charis SIL", "page": [574, 835]}).pdf)[0]
