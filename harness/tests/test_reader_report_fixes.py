"""What the chapter-by-chapter read of the edition found, held down.

Each of these is a page a reader met: `3-146`'s chapter title set as a run-in,
`3-148`'s WARS centred above its own run-in, `2-068`'s Fig. 240 missing, `1-098`'s
notes folded into one, and words left broken in the middle of a sentence.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

from conftest import jesup_rules

from harness import tei_html
from harness.detectors import _fold, resolve_break_hyphens
from harness.generate import _split_notes
from harness.state import note_mark
from harness.web.edition import _pooled_notes

R = jesup_rules()


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)

TITLES = {
    "chXXIII": {"number": "XXIII", "title": "Contact"},
    "chXXIII.2": {"number": "", "title": "Wars"},
    "chXXIII.3": {"number": "", "title": "Seventeenth Century Wars"},
    "chVI": {"number": "VI", "title": "Hunting"},
    "chVI.1": {"number": "", "title": "Hunting and fishing"},
    "chVI.2": {"number": "", "title": "Seal-Hunting"},
}


def _render(tmp_path: Path, body: str) -> str:
    p = tmp_path / "tei" / "chukchi-3-148.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f'<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="682"/>{body}'
                 '</body></text></TEI>', encoding="utf-8")
    return tei_html.render(p, TITLES)["html"]


def test_two_milestones_and_two_labels_are_both_run_in(tmp_path):
    got = _render(tmp_path,
                  '<milestone unit="section" n="chXXIII.2"/>'
                  '<milestone unit="subsection" n="chXXIII.3"/>'
                  '<p><label>WARS.</label> <label>Seventeenth Century Wars.</label>'
                  ' — Soon after</p>')
    assert "<h2" not in got
    assert '<span class="milestone anchor section" id="chXXIII.2"></span>' in got
    assert '<span class="milestone anchor subsection" id="chXXIII.3"></span>' in got


def test_one_label_answers_only_the_last_of_three_milestones(tmp_path):
    got = _render(tmp_path,
                  '<milestone unit="chapter" n="chVI"/>'
                  '<milestone unit="section" n="chVI.1"/>'
                  '<milestone unit="subsection" n="chVI.2"/>'
                  '<p><label>SEAL-HUNTING.</label> — The Maritime Chukchee</p>')
    assert '<h2 class="milestone chapter" id="chVI">' in got
    assert '<h2 class="milestone section" id="chVI.1">' in got
    assert '<span class="milestone anchor subsection" id="chVI.2"></span>' in got


def test_a_head_with_nothing_but_its_note_marker_is_a_head(tmp_path):
    got = _render(tmp_path,
                  '<milestone unit="chapter" n="chXXIII"/>'
                  '<p><label>XXIII. — CONTACT.</label><ref type="note" n="1">¹</ref></p>'
                  '<p>The first information</p>'
                  '<note n="1" place="bottom">The sketch.</note>')
    assert 'class="runin"' not in got
    assert '<h2 class="milestone chapter">' in got
    assert 'id="chXXIII"' in got
    assert '<span class="milestone-t">Contact' in got and 'CONTACT.' not in got
    assert 'href="#note-1"' in got


def test_a_minor_head_is_italic_by_its_own_case(tmp_path):
    got = _render(tmp_path,
                  '<milestone unit="subsection" n="chXXIII.3"/>'
                  '<p><label>Wars in the Eighteenth Century.</label> — In 1701</p>'
                  '<p><label>CHIEF <foreign>Kaˊcak</foreign>.</label> — A</p>')
    assert '<span class="runin runin-title">Wars in the' in got
    assert '<span class="runin">CHIEF' in got


def test_notes_a_keyed_line_runs_on_without_a_space_are_cut():
    rows = [(1, "¹ Krasheninnikoff, II, p. 204.² Bogoras, p. 352.³ Ibid., p. 342.")]
    assert [m for m, _ in _split_notes(rows)] == ["¹", "²", "³"]


def test_a_figure_locant_is_not_a_note():
    rows = [(1, "¹ See the thimble (Fig. 155, d² ) and the rest.")]
    assert [m for m, _ in _split_notes(rows)] == ["¹"]


def test_the_lexicon_decides_only_where_the_corpus_is_silent():
    def closed(tok, cuts, idx):
        return resolve_break_hyphens(tok, cuts, "1-001", idx, {"complexion", "sealskin",
                                                                "reindeer"}, rules=R)
    assert closed("com-plexion", [3], {})[0] == "complexion"
    assert closed("com-plexion", [3], {})[1][0]["verdict"] == "lexicon"
    witnessed = {"seal-skin": (81, frozenset({"1-002", "1-003"}))}
    assert closed("seal-skin", [4], witnessed)[0] == "seal-skin"
    assert closed("powder-meat", [6], {})[1][0]["verdict"] == "open"
    assert closed("rein-deer-hunts", [4], {})[0] == "reindeer-hunts"


def test_the_russian_dictionary_closes_a_russian_word_the_corpus_is_silent_on():
    def verdict(tok, cut, idx=None):
        out, vs = resolve_break_hyphens(nfd(tok), [cut], "1-031", idx or {}, rules=R)
        return out, vs[0]["verdict"]
    assert verdict("спу-скающемся", 3) == (nfd("спускающемся"), "dictionary")
    # The sentence's punctuation is no part of the word.
    assert verdict("«спу-скающемся,", 4) == (nfd("«спускающемся,"), "dictionary")
    # The old spelling's particle: two words, no joined one.
    assert verdict("тотъ-же", 4)[1] == "open"
    # A capital inside the closed part is a compound of names.
    assert verdict("Восточно-Сибирскимъ", 8)[1] == "open"
    # The corpus outranks the dictionary.
    seen = {_fold(nfd("при-шелъ")): (3, frozenset({"1-002"}))}
    assert verdict("при-шелъ", 3, seen)[1] == "kept"


def test_a_note_the_turn_cut_is_one_note_in_the_chapter():
    leaves = [
        {"ref": "3-044", "folio": 578, "doc": {"notes": [
            {"n": "4", "i": 1, "html": "hands were too sinful to take"}]}},
        {"ref": "3-045", "folio": 579, "doc": {"notes": [
            {"n": "", "i": 1, "html": "part in the holy act"},
            {"n": "1", "i": 2, "html": "Another."}]}},
    ]
    got = _pooled_notes(leaves)
    assert got[0]["notes"][0]["html"] == "hands were too sinful to take part in the holy act"
    assert [n["n"] for n in got[1]["notes"]] == ["1"]
    assert leaves[0]["doc"]["notes"][0]["html"] == "hands were too sinful to take"


# --- ten notes and more on a page: The Koryak 1-035 runs to ten, 1-397 to nineteen ------------

def test_a_note_of_two_digits_is_one_note():
    rows = [(0, "⁹ Ibid. ¹⁰ Bogoras, p. 640."), (1, "¹¹ Tale 21.")]
    assert [m for m, _ in _split_notes(rows)] == ["⁹", "¹⁰", "¹¹"]


def test_a_mark_of_two_digits_is_found_whole_and_not_as_its_first():
    from conftest import patterns_of

    from harness import generate as gen
    pats = patterns_of("bogoras-chukchee")
    body = ["<p>Quiˊkɪl¹ and the Creator.”¹⁰ This</p>"]
    assert gen._marker_sites(body, "¹", pats) == [(0, body[0].index("¹") + 1)]
    assert gen._marker_sites(body, "¹⁰", pats) == [(0, body[0].index("¹⁰") + 2)]
    assert gen._marker_sites(body, "⁰", pats) == []


def test_ten_notes_count_one_to_ten():
    from harness.detectors import footnote_report
    marks = [note_mark(n) for n in range(1, 11)]
    rep = footnote_report([f"word.{m}" for m in marks] + [f"{m} Ibid." for m in marks])
    assert rep["counts"] == dict.fromkeys(range(1, 11), 2) and not rep["gaps"] + rep["singletons"]


# --- a wrapped line that opens with a figure: The Koryak 2-443, "2 rubles" ---------------------

def test_a_figure_at_a_lines_head_is_answered_as_printed():
    from harness.proposal_check import _footnote_issues
    page = {"lines": {"0": {"text": "of it.¹"}, "1": {"text": "2 rubles. Besides, the"},
                      "2": {"text": "¹ See Part I."}}}
    assert [x["severity"] for x in _footnote_issues(page)] == ["defect"]
    page["lines"]["1"]["as_printed"] = {"Besides": "so"}
    assert _footnote_issues(page), "a note on another word answers nothing"
    page["lines"]["1"]["as_printed"] = {"2 rubles": "the price, full size on the line"}
    assert not _footnote_issues(page)


def test_two_notes_of_one_number_mark_the_text_once():
    """The Koryak 2-305 prints ¹, ² and ¹ again at its foot."""
    from conftest import patterns_of

    from harness.generate import _mark_notes
    body = ["<p>by Bogoras.¹ In a myth² it</p>"]
    rows = [(0, "¹ See Bogoras."), (1, "² See Part I."), (2, "¹ See Steller.")]
    marked, refs, notes = _mark_notes(body, rows, lambda r: " ".join(t for _, t in r),
                                      patterns_of("bogoras-chukchee"))
    assert (marked, refs, len(notes)) == (2, 2, 3)
    assert body[0].count('<ref type="note" n="1"') == 1 and body[0].endswith("it</p>")
