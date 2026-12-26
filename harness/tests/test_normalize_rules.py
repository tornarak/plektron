"""Corpus normal form: NFD, and the §2.9 spacing ruling. Both are mechanical, so
`--commit` may write them; every lookalike is report-only.
"""
import json
import unicodedata

import pytest
from conftest import jesup_rules

from harness.normalize import (
    _fix_spacing,
    _json_shape,
    _lookalikes,
    _spacing_hits,
)

R = jesup_rules()


class TestSpacing:
    """§2.9: the book sets a thin space before `;` `:` `,` `!` `?`; the edition does not."""

    @pytest.mark.parametrize("given,expected", [
        ("purpose ; but", "purpose; but"),
        ("purpose : but", "purpose: but"),
        ("one , two", "one, two"),
        ("two  spaces", "two spaces"),
        ("many     spaces", "many spaces"),
        ("a ;  b", "a; b"),
        ("Eh, eh !” answered", "Eh, eh!” answered"),
        ("my daughter !” said", "my daughter!” said"),
        ("Why not ? he asked", "Why not? he asked"),
    ])
    def test_collapses(self, given, expected):
        assert _fix_spacing(given) == expected

    @pytest.mark.parametrize("given", [
        "Fig. 102, a (??/???? ??/????), Clay Lamp",
        "unknown plate (?? ??)",
    ])
    def test_a_run_of_marks_is_notation_not_typesetting(self, given):
        """A caption writes an unknown figure number as `??/????`."""
        assert _fix_spacing(given) == given
        assert _spacing_hits(given) == []

    @pytest.mark.parametrize("given", [
        "already correct; fine",
        "  leading indent is not sentence spacing",
        "trailing spaces   ",
        "",
        "a\n\nb",
    ])
    def test_leaves_alone(self, given):
        assert _fix_spacing(given) == given

    def test_comment_lines_are_skipped(self):
        """`lexicon_extra.txt` indents its own `#` lines."""
        src = "#   usage:  harness lexicon\nreal  text"
        assert _fix_spacing(src) == "#   usage:  harness lexicon\nreal text"

    def test_hits_are_located_not_tallied(self):
        hits = _spacing_hits("one  two\nthree ; four")
        assert len(hits) == 2
        assert {h["line"] for h in hits} == {1, 2}

    def test_no_hits_on_clean_text(self):
        assert _spacing_hits("clean; text\nhere") == []

    def test_fix_is_idempotent(self):
        once = _fix_spacing("a  ;  b")
        assert _fix_spacing(once) == once

    # --- §2.9 is a rule about print, so it stops at the keyed text ------------
    #
    # An adjudicator's note (here `1-194`'s) has no printed spacing to drift from.

    COMMENTARY = ('  "12": {\n'
                  '   "text": "runners made from the outer  layer of the larch",\n'
                  '   "note": "Woke Nonsense  Line. i think it triggered on a speck",\n'
                  '   "resolved": "крень = к, р, е, н, ь  (soft sign, §2.7)"\n'
                  '  }')

    def test_commentary_fields_are_not_print(self):
        hits = _spacing_hits(self.COMMENTARY, commentary=True)
        assert [h["line"] for h in hits] == [2]      # the `text` line, nothing else

    def test_the_keyed_text_is_still_checked_beside_them(self):
        assert "outer" in _spacing_hits(self.COMMENTARY, commentary=True)[0]["token"]

    def test_the_writer_agrees_with_the_reporter(self):
        """Report and write are two walks over the same source; a write no report mentioned
        would be silent."""
        out = _fix_spacing(self.COMMENTARY, commentary=True)
        assert "Nonsense  Line" in out and "н, ь  (soft" in out
        assert "outer layer" in out

    def test_commentary_scoping_is_off_by_default(self):
        """Entity prose and `lexicon_extra.txt` have no such fields."""
        assert [h["line"] for h in _spacing_hits(self.COMMENTARY)] == [2, 3, 4]


class TestMarkerSpacing:
    """§2.10: a body reference sets tight, a note opener sets marker-space-text.

    They are told apart by whether a `"` precedes, which is how both file shapes mark the
    head of a transcribed line.
    """

    # Verbatim: the body offenders sit in ALTO `CONTENT`, the opener in a decision's
    # `text`.
    ALTO = ('    <String CONTENT="Nelson ¹) misspell it “Circassian”"/>\n'
            '    <String CONTENT="a well-known spit of whalebone ¹ (Fig. 51, a)"/>')
    OPENER = '   "text": "¹Bogoras, Chukchee Materials, p. 350."'
    RIGHT = ('    <String CONTENT="from both sides of his mouth.¹"/>\n'
             '   "text": "¹ See, for instance, Bogoras, p. 258."')

    def test_a_spaced_body_reference_is_reported_and_closed(self):
        assert [h["line"] for h in _spacing_hits(self.ALTO)] == [1, 2]
        out = _fix_spacing(self.ALTO)
        assert "Nelson¹)" in out and "whalebone¹ (Fig." in out

    def test_an_opener_with_no_space_is_reported_and_opened(self):
        assert len(_spacing_hits(self.OPENER)) == 1
        assert '"¹ Bogoras,' in _fix_spacing(self.OPENER)

    def test_the_two_rules_do_not_fight_over_the_same_marker(self):
        """The body rule's lookbehind excludes `"`; otherwise each rule would undo the
        other on an opener."""
        assert _spacing_hits(self.RIGHT) == []
        assert _fix_spacing(self.RIGHT) == self.RIGHT

    # `2-018` L33, verbatim: two short notes set run-in on one physical line.
    TWO_OPENERS = ('   "text": "¹ Regarding deceased people who come back as '
                   '“spirits,” see Chapter XVII. ² See p. 42."')

    def test_a_second_opener_on_one_line_is_not_tightened(self):
        """The quote settles only the first marker on a line. Tightening `XVII. ²` would
        glue note 2's opener onto note 1's text."""
        assert _spacing_hits(self.TWO_OPENERS) == []
        assert _fix_spacing(self.TWO_OPENERS) == self.TWO_OPENERS

    def test_a_body_line_is_still_tightened(self):
        """That exception is only for lines that open a note."""
        assert [h["line"] for h in _spacing_hits(self.ALTO)] == [1, 2]

    def test_the_writer_agrees_with_the_reporter(self):
        for text in (self.ALTO, self.OPENER, self.TWO_OPENERS, self.RIGHT):
            assert (_fix_spacing(text) != text) == bool(_spacing_hits(text))

    def test_the_fast_probe_does_not_reject_a_marker_hit(self):
        """`_spacing_hits` returns early on `_SPACING_ANY`, so a pattern missing
        from that probe is a rule that never runs on a real file."""
        assert _spacing_hits(self.ALTO) and _spacing_hits(self.OPENER)

    def test_a_marker_quoted_in_commentary_is_left_alone(self):
        """`_skip_line` scopes every spacing rule, not just §2.9's two."""
        note = '   "note": "the opener on line 43 reads ¹Compare, tight"'
        assert _spacing_hits(note, commentary=True) == []
        assert _fix_spacing(note, commentary=True) == note
        # …and off by default, so ALTO and the data files still report.
        assert len(_spacing_hits(note)) == 1


class TestNFD:
    """NFD corpus-wide, and never NFKC."""

    def test_nfkc_would_destroy_two_inventory_glyphs(self):
        """U+1D4B -> U+025B and U+02D9 -> space + combining dot, so every `normalize()`
        call must name its form."""
        assert unicodedata.normalize("NFKC", "ᵋ") != "ᵋ"
        assert unicodedata.normalize("NFKC", "˙") != "˙"

    def test_nfd_preserves_them(self):
        for ch in "ᵋ˙ɪᴀᴇʟɵˊ":
            assert unicodedata.normalize("NFD", ch) == ch

    def test_nfd_decomposes_the_marked_letters(self):
        assert unicodedata.normalize("NFD", "ê") == "ê"
        assert unicodedata.normalize("NFD", "ñ") == "ñ"

    def test_precomposed_and_decomposed_are_invisible_to_each_other(self):
        """Why `proposal set` normalizes on write: a hand-typed precomposed letter does not
        compare equal to the file's own."""
        assert "ñ" != "ñ"
        assert unicodedata.normalize("NFD", "ñ") == "ñ"


class TestLookalikeCensus:
    def test_reports_one_record_per_occurrence(self):
        hits = _lookalikes("a´b and another ´ here", R)
        assert len(hits) == 2

    def test_clean_text_yields_nothing(self):
        assert _lookalikes("ordinary English prose, with a semicolon; fine", R) == []

    def test_curly_quotes_are_not_flagged_corpus_wide(self):
        """English prose reproduces the print. See tests/test_lookalike_scope.py."""
        assert _lookalikes("he said “yes” and ‘no’", R) == []

    def test_hit_names_what_it_traps(self):
        (hit,) = _lookalikes("x´y", R)
        assert "U+02CA" in hit["trap"]
        assert hit["token"] == "x´y"  # located to a token, not just a line


class TestTheShapeCheckToleratesItsOwnPass:
    """`_json_shape` must be blind to exactly what this pass may change, or it reports a
    successful write as `ABORTED`. Folding runs of whitespace is not enough: `_fix_spacing`
    also removes a space outright, and restores one after a footnote opener."""

    def _shape(self, tmp_path, text: str):
        p = tmp_path / "proposal.json"
        p.write_text(json.dumps({"lines": {"1": {"text": text}}}), encoding="utf-8")
        return _json_shape(p)

    @pytest.mark.parametrize("given", [
        "purpose ; but", "eh !”", "daughter !”", "solstices ; but", "who ?”",
    ])
    def test_a_collapsed_space_does_not_move_the_shape(self, tmp_path, given):
        after = _fix_spacing(unicodedata.normalize("NFD", given), commentary=True)
        assert after != given, "fixture must actually exercise the collapse"
        assert self._shape(tmp_path, given) == self._shape(tmp_path, after)

    def test_a_real_content_change_still_moves_it(self, tmp_path):
        assert self._shape(tmp_path, "one two") != self._shape(tmp_path, "one three")
        assert self._shape(tmp_path, "gɪn") != self._shape(tmp_path, "g̣ɪn")

    def test_a_lost_line_still_moves_it(self, tmp_path):
        one = tmp_path / "one.json"
        two = tmp_path / "two.json"
        one.write_text(json.dumps({"lines": {"1": {"text": "a"}, "2": {"text": "b"}}}),
                       encoding="utf-8")
        two.write_text(json.dumps({"lines": {"1": {"text": "a"}}}), encoding="utf-8")
        assert _json_shape(one) != _json_shape(two)
