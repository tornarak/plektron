"""A new word a letter or a mark away from one the book has: `reading check` asks, showing
both off the scan; a reader who keeps it is read over, blind, by a second (`reading blind`)."""
from __future__ import annotations

import json

import pytest
from PIL import Image

from harness.cli import main
from harness.lookup import index, near_forms
from harness.proposal_check import ADVISORY, DEFECT, check
from harness.tests.test_lookup import _store, nfd

KNOWN, SLIP = nfd("Nuˊnlig̣ren"), nfd("Nuˊnlig̣ran")
ISSUE = "close to a word the book has"


@pytest.fixture
def root(tmp_path):
    """1-051 is confirmed and prints `Nuˊnlig̣ren`; 1-060 is being read."""
    root = _store(tmp_path, "1-051")
    read(root, {"0": {"text": f"west of {SLIP}, there"}, "1": {"text": "stands a hill"}})
    return root


def read(root, lines):
    d = root / "review/1-060"
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.json").write_text(json.dumps({"lines": lines}, ensure_ascii=False))


def lines(root):
    return json.loads((root / "review/1-060/proposal.json").read_text())["lines"]


def asked(root):
    return [i for i in check(root / "review/1-060/proposal.json", "1-060", root)
            if i["issue"] == ISSUE]


def test_one_letter_or_one_mark_away_is_near(root):
    idx = index(root)
    for form in (SLIP, nfd("Nuˊnligren"), nfd("Nuˊnlig̣renn"), nfd("nunlig̣ren")):
        assert [f["form"] for f in near_forms(form, root, idx)] == [KNOWN], form
    for form in (KNOWN, KNOWN.lower(), nfd("Nuˊnlig̣aan"), nfd("Weˊlen")):
        assert near_forms(form, root, idx) == [], form


def test_a_short_word_is_near_everything_and_is_not_asked_about(root):
    idx = {**index(root)}
    assert near_forms(nfd("eˊñe"), root, idx) == []


def test_a_word_broken_at_the_line_end_is_asked_about_whole(root):
    head, tail = SLIP[:-3], SLIP[-3:]
    read(root, {"0": {"text": f"west of {head}-"}, "1": {"text": f"{tail} there"}})
    assert [(i["line"], i["token"]) for i in asked(root)] == [("0", SLIP)]
    read(root, {"0": {"text": f"west of {head}-", "as_printed": {SLIP: "a clear a"}},
                "1": {"text": f"{tail} there"}})
    assert not asked(root)


def test_the_check_wants_an_answer(root):
    [i] = asked(root)
    assert (i["line"], i["token"], i["severity"]) == ("0", SLIP, DEFECT) and KNOWN in i["detail"]
    read(root, {"0": {"text": f"west of {KNOWN}, there"}})
    assert not asked(root)
    read(root, {"0": {"text": f"west of {SLIP}, there", "as_printed": {SLIP: "a clear a"}},
                "1": {"text": f"and {SLIP}"}})
    assert not asked(root), "kept once is kept on the page"


def test_a_word_the_reader_listed_is_asked_about_though_nothing_marks_it(root):
    from harness.tests.test_proposal_marks import _proposal
    _proposal(root, "1-052", ["x"])
    p = root / "review/1-052/proposal.json"
    p.write_text(json.dumps({"lines": {"0": {"text": "a ramkin", "native": "ramkin"}}}))
    read(root, {"0": {"text": "a remkin", "native": "remkin"}})
    assert [i["token"] for i in asked(root)] == ["remkin"]


@pytest.fixture
def scanned(root):
    """The same, with a raster and boxes for both pages."""
    ns = "http://www.loc.gov/standards/alto/ns-v4#"
    (root / "scans").mkdir(exist_ok=True)
    for ref in ("1-051", "1-060"):
        Image.new("1", (2000, 3000), 1).save(root / f"scans/chukchi-{ref}.png")
    body = "".join(
        f'<TextLine ID="mz_1-060_l{i}" HPOS="200" VPOS="{300 + 80 * i}" WIDTH="1600" HEIGHT="50">'
        f'<Shape><Polygon POINTS="200 {300 + 80 * i} 1800 {350 + 80 * i}"/></Shape>'
        '<String CONTENT="x"/></TextLine>' for i in range(2))
    (root / "mz/ocr").mkdir(parents=True)
    (root / "mz/ocr/chukchi-1-060.xml").write_text(
        f'<alto xmlns="{ns}"><Layout><Page WIDTH="2000" HEIGHT="3000"><PrintSpace HPOS="0" '
        f'VPOS="0" WIDTH="2000" HEIGHT="3000"><TextBlock ID="b">{body}</TextBlock>'
        "</PrintSpace></Page></Layout></alto>", encoding="utf-8")
    return root


def run(root, *argv):
    return main(["reading", *argv, "--root", str(root), "--json"])


def test_check_draws_both_words_on_one_sheet_and_logs_it(scanned, capsys):
    assert run(scanned, "check", "1-060") == 1
    said = capsys.readouterr()
    [sheet] = (scanned / "review/1-060/zoom").glob("pairs-*.png")
    assert str(sheet) in said.out + said.err
    log = [json.loads(x) for x in
           (scanned / "review/1-060/calls.jsonl").read_text().splitlines()]
    assert log[-1]["action"] == "pairs"
    assert {b[0] for b in log[-1]["boxes"]} == {"1-060", "1-051"}


CHANGED = "an ordinary word the draft reads otherwise"


def draft(root, *texts):
    p = root / "mz/ocr/chukchi-1-060.xml"
    s = p.read_text(encoding="utf-8")
    for t in texts:
        s = s.replace('CONTENT="x"', f'CONTENT="{t}"', 1)
    p.write_text(s, encoding="utf-8")


def changed(root):
    return [(i["line"], i["token"], i["severity"]) for i in
            check(root / "review/1-060/proposal.json", "1-060", root) if i["issue"] == CHANGED]


def test_an_ordinary_word_changed_by_a_letter_is_shown_back(scanned, capsys):
    """A misprint put right in silence, and one invented, both look like this."""
    draft(scanned, "the vioces of men.3", "a word stands here")
    read(scanned, {"0": {"text": "the voices of men"}, "1": {"text": "a ward stands here"}})
    assert changed(scanned) == [("0", "voices", ADVISORY), ("1", "ward", ADVISORY)]
    assert run(scanned, "check", "1-060") == 0
    capsys.readouterr()
    assert len(list((scanned / "review/1-060/zoom").glob("pairs-*.png"))) == 1
    read(scanned, {"0": {"text": "the vioces of men", "misprint": {"vioces": "voices"}},
                   "1": {"text": "a ward stands here", "as_printed": {"ward": "a clear a"}}})
    assert not changed(scanned)


def test_a_swap_the_draft_makes_all_over_the_page_is_its_habit(scanned):
    draft(scanned, "tbat otber wbich", "tbere the vioces")
    read(scanned, {"0": {"text": "that other which"}, "1": {"text": "there the voices"}})
    assert changed(scanned) == [("1", "voices", ADVISORY)]


def test_a_native_word_is_not_an_ordinary_one(scanned):
    draft(scanned, "west of Nunligran", "a ramkin")
    read(scanned, {"0": {"text": f"west of {SLIP}"}, "1": {"text": "a remkin", "native": "remkin"}})
    assert not changed(scanned)


def keep(root):
    read(root, {"0": {"text": f"west of {SLIP}, there", "as_printed": {SLIP: "a clear a"}},
                "1": {"text": "stands a hill"}})


def test_a_kept_word_is_cut_for_a_reader_who_is_told_nothing(scanned, capsys):
    keep(scanned)
    assert run(scanned, "blind", "1-060") == 0
    said = capsys.readouterr()
    sheets = list((scanned / "review/1-060/blind").glob("*.png"))
    assert len(sheets) == 1
    assert f"{sheets[0].parent}/: {sheets[0].name}\n" in said.out + said.err
    prompt = (said.out + said.err).split("PROMPT")[1]
    assert SLIP not in prompt and KNOWN not in prompt


@pytest.mark.parametrize("read_as,agrees", [(f"of {SLIP}, th", True), (f"of {KNOWN}", False)])
def test_the_second_reading_is_kept_beside_the_line(scanned, capsys, read_as, agrees):
    keep(scanned)
    place = place_of(scanned, capsys)
    assert run(scanned, "blind", "1-060", place, "--value", read_as, "--by", "model:b") == 0
    told = capsys.readouterr()
    assert SLIP not in (told.out + told.err).replace(read_as, ""), "it is not told what the first reader wrote"
    assert lines(scanned)["0"]["second"] == {
        place.split("@")[1]: {"read": read_as, "by": "model:b"}}
    assert lines(scanned)["0"]["text"] == f"west of {SLIP}, there"
    assert run(scanned, "blind", "1-060") == 0
    [row] = json.loads(capsys.readouterr().out)
    assert row["agrees"] is agrees


def place_of(root, capsys):
    capsys.readouterr()
    run(root, "blind", "1-060")
    return json.loads(capsys.readouterr().out)[0]["place"]


def test_a_place_nobody_asked_about_is_refused(scanned, capsys):
    keep(scanned)
    assert run(scanned, "blind", "1-060", "1@50", "--value", "hill", "--by", "model:b") != 0


def test_a_kept_word_draws_no_advisory_about_its_spelling(root):
    word = nfd("Nɪˊlgɪn")
    read(root, {"0": {"text": f"the {word} came", "resolved": "U+02CA, U+026A"}})
    path = root / "review/1-060/proposal.json"
    said = [i for i in check(path, "1-060", root) if word in i["token"]]
    assert any("suffix" in i["issue"] for i in said)
    read(root, {"0": {"text": f"the {word} came", "resolved": "U+02CA, U+026A",
                      "as_printed": {word: "no dot under the g"}}})
    assert not [i for i in check(path, "1-060", root) if word in i["token"]]


def printed_line(words, width=2000, letter=20, between=6, gap=70):
    """A line of print in bars, letterspaced: the image and where each word stands on it."""
    img, x, at = Image.new("1", (width, 50), 1), 12, []
    for w in words:
        start = x
        for _ in w:
            img.paste(0, (x, 14, x + letter, 38))
            x += letter + between
        at.append((start, x - between))
        x += gap - between
    return img.crop((0, 0, x, 50)), at


@pytest.mark.parametrize("form", ["ab", "target", "word"])
def test_a_strip_holds_whole_words_and_the_one_asked_about(form):
    from harness.strips import middle, words_at
    words = ["ab", "cd", "ef", "gh", "ij", "target", "kl", "a", "last", "word"]
    text = " ".join(words)
    img, at = printed_line(words)
    assert words_at(img, text) == at
    a, b = middle(img, text, form, 335)
    lo, hi = at[words.index(form)]
    assert a <= lo and hi <= b and b - a <= 335 + 70
    assert not [w for w in at if w[0] < a < w[1] or w[0] < b < w[1]], "no word is cut"


def test_a_line_whose_gaps_are_not_its_words_gives_no_places():
    from harness.strips import words_at
    img, _ = printed_line(["ab", "a", "abcdefghijkl", "abc"])
    assert words_at(img, "ab abcdefghijkl a abc") is None
    assert words_at(img, "") is None


def test_a_word_that_cannot_be_placed_is_shown_wide(scanned):
    from harness.strips import _cut
    [(_, img, box)] = _cut([[("0@50", "1-060", "0", f"west of {SLIP}, there", SLIP)]], scanned)
    assert box[-1] == 2 and box[4] - box[2] > 600


def test_a_speck_past_the_line_and_a_box_wider_than_it_move_no_word():
    from harness.strips import middle, words_at
    words = ["ab", "cd", "target", "kl"]
    img, at = printed_line(words)
    wide = Image.new("1", (3000, 50), 1)
    wide.paste(img, (900, 0))
    wide.paste(0, (2900, 20, 2902, 23))
    there = [(a + 900, b + 900) for a, b in at]
    assert words_at(wide, "ab cd target kl") == there
    a, b = middle(wide, "ab cd targ et k l", "targ", 335)     # placed by the letters alone
    assert a <= there[2][0] and there[2][1] - 60 <= b


def test_a_letter_two_alphabets_share_is_one_reading(tmp_path):
    from harness.strips import _same
    root = _store(tmp_path, "1-051")
    at = root / "config/keying.json"
    at.write_text(json.dumps({**json.loads(at.read_text()), "script_folds": {
        "Cyrl": {"pairs": {"o": "о"}, "keep": "L l"}}}))
    assert _same("Lо́l", "Lól-", root)
    assert not _same("Lо́l", "Lál-", root)


def test_half_a_hyphened_word_is_compared_as_the_strip_shows_it(root):
    from harness.strips import kept, place
    text = "Weˊlen-kɪn. The"
    for read_as, agrees in ((nfd("Weˊlen-kɪn. The"), True), (nfd("Weˊlin-kɪn."), False)):
        read(root, {"0": {"text": nfd(text), "doubt": {nfd("kɪn"): "or a dot"}, "second": {
            place("0", text, "kɪn").split("@")[1]: {"read": read_as, "by": "model:b"}}}})
        assert [w["agrees"] for w in kept("1-060", root)] == [agrees]
