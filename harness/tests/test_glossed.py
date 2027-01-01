"""Which gloss stands under which word, off the scan (`harness/glossed.py`)."""
from __future__ import annotations

import json

import pytest
from PIL import Image, ImageDraw

from harness import glossed

PAGE = "1-001"


def _draw(img, y: int, words: list[tuple[int, str]], tall: int = 20) -> dict:
    """A row of words as bars of ink, ten columns a letter, and the row's record. A gloss is
    in smaller type."""
    d = ImageDraw.Draw(img)
    for x, w in words:
        for i in range(len(w)):
            d.rectangle([x + 10 * i, y + 5, x + 10 * i + 7, y + 5 + tall], fill=0)
    end = words[-1][0] + 10 * len(words[-1][1])
    return {"hpos": words[0][0], "vpos": y, "width": end - words[0][0], "height": 30,
            "text": " ".join(w for _, w in words), "zone": "MainZone-Other"}


@pytest.fixture
def page(tmp_path, monkeypatch):
    """Two native words, the first glossed over two rows, a number in the margin between."""
    img = Image.new("L", (800, 400), 255)
    rows = [_draw(img, 20, [(100, "akomuk"), (400, "kaiuk")]),
            _draw(img, 60, [(90, "he"), (120, "sat"), (420, "boat")], 14),
            _draw(img, 64, [(20, "476")]),
            _draw(img, 100, [(110, "down,")], 14),
            _draw(img, 135, [(100, "Sung"), (200, "by")], 14),
            _draw(img, 300, [(100, "English"), (200, "again")], 14)]
    for i, r in enumerate(rows):
        r |= {"index": i, "line_id": f"mz_{PAGE}_l{i}"}
    (tmp_path / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "native_langs": ["ypk"], "interlinear": True}))
    (tmp_path / "scans").mkdir()
    img.save(tmp_path / "scans" / f"chukchi-{PAGE}.png")
    (tmp_path / "text.xml").write_text("")
    monkeypatch.setattr("harness.readings.text_source", lambda ref, root: (
        tmp_path / "text.xml", "llm"))
    monkeypatch.setattr("harness.lines.page_lines", lambda *a, **k: rows)
    monkeypatch.setattr("harness.review.load_proposal", lambda ref, root: {
        0: {"native": "akomuk kaiuk"}})
    monkeypatch.setattr("harness.zones.read_zones", lambda ref, root, store: [
        {"label": "MainZone-Other", "y0": 0, "y1": 132}, {"label": "MainZone-Other", "y0": 133, "y1": 400}])
    yield tmp_path


def test_a_gloss_goes_to_the_word_it_stands_under_over_both_its_rows(page):
    assert glossed.under(page, f"mz_{PAGE}_l0", "akomuk") == "he sat down,"
    assert glossed.under(page, f"mz_{PAGE}_l0", "Kaiuk") == "boat"


def test_a_row_of_gloss_and_what_stands_in_another_block_have_none(page):
    assert glossed.under(page, f"mz_{PAGE}_l1", "sat") == ""
    assert not {"English", "Sung"} & {*" ".join(glossed.printed(page, [PAGE])).split()}


def test_a_whole_gloss_is_the_books_own_words(page):
    assert glossed.printed(page, [PAGE]) == ("he sat down,", "boat")


def test_a_native_word_broken_at_a_rows_end_has_what_is_under_both_halves(monkeypatch, tmp_path):
    monkeypatch.setattr(glossed, "interlinear", lambda root: True)
    monkeypatch.setattr(glossed, "_page", lambda root, ref: {
        f"mz_{PAGE}_l0": [("maˊtɪn", "so that"), ("akluyaṛuˊ-", "we grew")],
        f"mz_{PAGE}_l2": [("tukut", "poor"), ("ilaṛaˊtmɪ,", "of song,")]})
    assert glossed.under(tmp_path, f"mz_{PAGE}_l0", "akluyaṛuˊ-tukut") == "we grew poor"
    assert glossed.under(tmp_path, f"mz_{PAGE}_l0", "akluyaṛuˊtukut") == "we grew poor"
    assert glossed.under(tmp_path, f"mz_{PAGE}_l2", "ilaṛaˊtmɪ") == "of song,"
    assert "we grew poor" in glossed.printed(tmp_path, [PAGE])


def test_a_block_is_set_with_each_gloss_at_its_word_and_a_word_without_one_kept(
        monkeypatch, tmp_path):
    """The second native row's first word is the end of the first row's last."""
    import harness.text as text
    rows = [({"line_id": i, "index": n}, over) for n, (i, over) in enumerate(
        [("a", None), ("b", "a"), ("c", None), ("d", "c")])]
    monkeypatch.setattr(glossed, "_rows", lambda root, ref: rows)
    monkeypatch.setattr(glossed, "_placed", lambda root, ref: {
        "a": [(0, 40, "yaˊña"), (60, 90, "unaˊ-")], "b": [(60, 80, "this")],
        "c": [(0, 30, "ñuk"), (50, 90, "tawaˊni")], "d": [(0, 20, "one"), (50, 80, "here")]})

    class Book:
        def lines(self, ref):
            return [r for r, _ in rows]

        def rows(self, ref):
            return [(None, [(0, "yaˊña unaˊ-ñuk"), (1, "this"), (2, "tawaˊni"),
                            (3, "one here")])], []
    monkeypatch.setattr(text, "book", lambda root: Book())
    got = glossed.structure(tmp_path, PAGE, "a", "d")
    assert "<seg>yaˊña</seg>" in got and '<seg xml:id="w2">unaˊ-ñuk</seg>' in got
    assert '<seg corresp="#w2">one</seg> <seg corresp="#w3">here</seg>' in got
    from lxml import etree

    from harness.tei_html import _interlinear
    lg = etree.fromstring(got.replace("<lg ", '<lg xmlns="http://www.tei-c.org/ns/1.0" ', 1))
    assert [(s.text, [g.text for g in under]) for s, under in _interlinear(lg)] == [
        ("yaˊña", []), ("unaˊ-ñuk", ["this", "one"]), ("tawaˊni", ["here"])]


def test_a_word_broken_at_a_rows_end_is_whole_with_its_hyphen_and_without():
    assert glossed._run(["reindeer-", "buck,"]) == "reindeer-buck,"


def test_a_gloss_a_rows_end_broke_may_be_written_whole_and_keep_its_own_hyphen(
        monkeypatch, tmp_path):
    monkeypatch.setattr(glossed, "interlinear", lambda root: True)
    monkeypatch.setattr(glossed, "_page", lambda root, ref: {
        f"mz_{PAGE}_l0": [("uyeˊṛmɪ", "with a har-poon-line,")]})
    said = glossed.printed(tmp_path, [PAGE])
    assert "with a harpoon-line," in said and "with a har-poon-line," in said


def test_a_book_that_does_not_say_it_is_glossed_has_no_glosses(page):
    from harness.layout import _project
    (page / "project.json").write_text(json.dumps({"stem": "chukchi", "native_langs": ["ypk"]}))
    _project.cache_clear()
    assert glossed.under(page, f"mz_{PAGE}_l0", "akomuk") == ""
    assert glossed.printed(page, [PAGE]) == ()


def test_a_row_is_native_by_the_size_of_its_type_not_by_its_words(monkeypatch, tmp_path):
    """A song half in mock-English, a native name in a gloss, and a number in the margin
    (*The Eskimo of Siberia*, 1-035, 1-047)."""
    from PIL import Image, ImageDraw
    monkeypatch.setattr(glossed, "stem_for", lambda ref, root: "x")
    texts = [("a", "uñaˊlik, uñoˊxkutixu", 44), ("b", "whiskered one", 31),
             ("c", "fall can to drinkin", 44), ("d", "Ukiˊṛalwak", 31), ("e", "475", 44)]
    img = Image.new("L", (3000, 600), 255)
    draw, recs = ImageDraw.Draw(img), []
    for n, (i, text, tall) in enumerate(texts):
        y = 20 + 100 * n
        for k in range(len(text)):
            draw.rectangle((20 + 60 * k, y, 50 + 60 * k, y + tall - 1), fill=0)
        recs.append({"line_id": i, "index": n, "text": text, "hpos": 0, "vpos": y - 10,
                     "width": 3000, "height": 80})
    assert glossed._native(PAGE, tmp_path, recs) == {"a", "d"}      # no scan: by its words
    (tmp_path / "scans").mkdir()
    img.save(tmp_path / "scans" / "x.png")
    assert glossed._native(PAGE, tmp_path, recs) == {"a", "c"}


def test_a_stop_standing_off_its_word_is_no_word(monkeypatch):
    """*The Eskimo of Siberia*, 1-031: `O women! here do run`, the mark as far from its word
    as the next word is."""
    img = Image.new("L", (900, 40), 255)
    draw, x, want = ImageDraw.Draw(img), 10, []
    for word, stop in (("women", "!"), ("here", ""), ("together", ","), ("do", "")):
        start = x
        for _ in word:
            draw.rectangle((x, 5, x + 15, 30), fill=0)
            x += 20
        if stop:
            x += 15
            draw.rectangle((x, 5, x + 3, 30), fill=0)
            x += 8
        want.append((start, x - 4))
        x += 15
    assert glossed._fitted(img, ["women!", "here", "together,", "do"]) == want


def test_a_book_with_a_few_glossed_pages_names_them(page):
    """*The Koryak* glosses nine pages, and its list of names is no glossed text."""
    from harness import layout
    f = page / "project.json"

    def say(v):
        f.write_text(json.dumps({"stem": "chukchi", "native_langs": ["ypk"], "interlinear": v}))
        for c in (layout._project, glossed._paged, glossed._places_of):
            c.cache_clear()
    say([PAGE])
    assert glossed.under(page, f"mz_{PAGE}_l0", "Kaiuk") == "boat"
    say(["1-002"])
    assert glossed.under(page, f"mz_{PAGE}_l0", "Kaiuk") == "" and layout.interlinear(page)
    say("1-002")
    with pytest.raises(layout.ProjectError):
        layout.interlinear(page)
