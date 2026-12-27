"""A `note` that names a lexicon key while the line's form is typed by hand.

The check compares the key's expansion with the line, not the mention of a key: a
reader whose page differs from the corpus is right to say so in a note, and must not
be flagged (`test_a_page_that_reads_against_the_corpus_is_silent`).
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from harness.proposal_check import (
    _KEY_MARK,
    _NOTE_KEY,
    ADVISORY,
    _named_key_issues,
    could_name_key,
)


def nfd(s: str) -> str:
    """Every literal here goes through this: an editor may save `ê` composed, and the
    corpus is NFD."""
    return unicodedata.normalize("NFD", s)


def _bucket(key: str, form: str, refs: list[str]) -> dict:
    """One bucket in `lookup.index`'s full shape: `expand` reads only `form`, but the
    `search` fallback reads `count` too."""
    entry = {"form": nfd(form), "count": len(refs) * 2, "confirmed": len(refs) * 2,
             "refs": refs, "lines": []}
    return {"forms": {key: entry}, "refs": refs}


#: Two keyed forms, passed as `lex` so no test here needs a corpus on disk.
#: `Čêpaˊt` is `3-142`'s, reachable by the query `Cepa't` but not as a key.
LEX = {
    "by_key": {"taka'lhi_n": "b1", "C^e+pa't": "b2"},
    "buckets": {"b1": _bucket("taka'lhi_n", "takaˊlhɪn",
                              ["3-003", "3-006", "3-007"]),
                "b2": _bucket("C^e+pa't", "Čêpaˊt", ["3-106", "3-107"])},
    "unkeyable": {},
}

HIT = "note names"


def _issues(text: str, note: str, as_typed: str = "") -> list[dict]:
    text = nfd(text)
    rec = {"text": text, "note": nfd(note)}
    if as_typed:
        rec["as_typed"] = nfd(as_typed)
    return _named_key_issues("2", rec, text, Path("."), LEX)


class TestItFires:
    def test_a_bare_key_beside_a_hand_typed_form(self):
        out = _issues("the noun takaˊlhɪn (“mate”)",
                      "Cf. lexicon key taka'lhi_n -> takaˊlhɪn.")
        assert len(out) == 1
        assert HIT in out[0]["issue"]
        assert out[0]["token"] == "takaˊlhɪn"

    def test_a_brace_in_a_note_is_the_same_finding(self):
        # As on `3-088`. A brace does nothing in a note.
        out = _issues("the noun takaˊlhɪn (“mate”)",
                      "Matches lexicon key {taka'lhi_n} -> takaˊlhɪn; confirmed 4x.")
        assert len(out) == 1

    def test_it_advises_and_never_gates(self):
        # The text is already correct.
        out = _issues("takaˊlhɪn", "Cf. lexicon key taka'lhi_n.")
        assert [i["severity"] for i in out] == [ADVISORY]

    def test_a_second_key_on_a_line_that_used_a_first(self):
        # Per key, not per line.
        out = _issues("Kɪntaˊ and takaˊlhɪn",
                      "keys {ke'let} and {taka'lhi_n}", as_typed="{ke'let}")
        assert len(out) == 1


class TestItStaysQuiet:
    def test_a_page_that_reads_against_the_corpus_is_silent(self):
        # As on `3-085`, `3-092` and `3-103`.
        assert _issues("the noun takaˊlhin (“mate”)",
                       "Corpus holds taka'lhi_n -> takaˊlhɪn; this page sets "
                       "plain i. Keyed as read.") == []

    def test_the_handle_was_used(self):
        assert _issues("the noun takaˊlhɪn",
                       "Cf. lexicon key taka'lhi_n.",
                       as_typed="the noun {taka'lhi_n}") == []

    def test_a_note_naming_no_key(self):
        assert _issues("takaˊlhɪn", "dot below g confirmed at 4x.") == []

    def test_a_lookup_that_returned_nothing(self):
        # As on `3-087`, `3-091` and `3-098`: the note names no key.
        assert _issues("gɪnaˊn", "reading lookup returned no match; keyed by "
                                 "hand from the raster.") == []

    @pytest.mark.parametrize("note", ["", None])
    def test_no_note(self, note):
        assert _named_key_issues("2", {"text": "takaˊlhɪn", "note": note},
                                 "takaˊlhɪn", Path("."), LEX) == []


class TestTheTrigger:
    """What makes a note worth building the corpus index for. A miss here is silent,
    so a key's own marks trigger it as well as the word list."""

    @pytest.mark.parametrize("note", [
        "Cf. lexicon key taka'lhi_n.",
        "lookup gave taka'lhi_n",          # names neither "key" nor "lexicon"
        "Matches {taka'lhi_n} -> takaˊlhɪn",
        "corpus has taka'lhi_n here",      # no announcing word at all
        "cf. Ai'g.i_nto",                  # dot-below, no word
        "cf. Omre+lqo't",                  # circumflex
        "cf. C^a'ki_he+t",                 # caron
        "cf. Ta'n*n~i_t",                  # palatalization
        "cf. Telqa:'p",                    # diaeresis
    ])
    def test_it_triggers(self, note):
        assert could_name_key(note)

    @pytest.mark.parametrize("note", [
        "dot below g confirmed at 4x.",
        "the reader's own reading; don't harmonize",   # apostrophes only
        "stray ink speck above the d of would; not keyed",
        "",
    ])
    def test_it_does_not(self, note):
        assert not could_name_key(note)

    def test_the_apostrophe_alone_is_not_a_mark(self):
        # Or every English note with a `don't` would build the index.
        assert _NOTE_KEY.match("don't")
        assert not _KEY_MARK.search("don't")


class TestTheIndexIsLazy:
    """`index` walks the corpus; most pages must never pay for it."""

    def test_a_note_that_names_nothing_never_loads_it(self):
        calls = []

        def loader():
            calls.append(1)
            return LEX

        assert _named_key_issues("2", {"text": "takaˊlhɪn",
                                       "note": "dot below g confirmed at 4x."},
                                 "takaˊlhɪn", Path("."), loader) == []
        assert calls == []

    def test_a_note_whose_only_token_is_already_a_used_handle(self):
        # The note triggers, but the line used that very handle.
        calls = []

        def loader():
            calls.append(1)
            return LEX

        assert _named_key_issues("2", {"text": "takaˊlhɪn",
                                       "note": "used key {taka'lhi_n}",
                                       "as_typed": "{taka'lhi_n}"},
                                 "takaˊlhɪn", Path("."), loader) == []
        assert calls == []

    def test_it_loads_once_when_there_is_something_to_resolve(self):
        calls = []

        def loader():
            calls.append(1)
            return LEX

        out = _named_key_issues("2", {"text": "the noun takaˊlhɪn",
                                      "note": "Cf. lexicon key taka'lhi_n."},
                                "the noun takaˊlhɪn", Path("."), loader)
        assert len(out) == 1
        assert calls == [1]


class TestANoteMayNameTheQueryNotTheKey:
    """`3-142`: "reading lookup 'Cepa't' returned no key" beside five hand-typed
    `Čêpaˊt`, though that query returns the key `C^e+pa't`.

    `expand` needs the key itself; `search` also takes the query. Only a single usable
    row counts: with two, picking one would settle a spelling.
    """

    def _issues(self, text, note):
        text = nfd(text)
        return _named_key_issues("5", {"text": text, "note": nfd(note)}, text,
                                 Path("."), LEX)

    def test_the_query_spelling_still_finds_it(self):
        out = self._issues(
            "Čêpaˊt lost a few animals",
            "reading lookup 'Cepa't' returned no key.")
        assert len(out) == 1

    def test_it_names_what_the_note_wrote_and_the_key_both(self):
        out = self._issues(
            "Čêpaˊt lost a few animals",
            "reading lookup 'Cepa't' returned no key.")
        assert "C^e+pa't" in out[0]["issue"]
        assert "Cepa" in out[0]["issue"]
        assert "reaches the key" in out[0]["issue"]

    def test_a_query_whose_form_the_line_lacks_is_silent(self):
        assert self._issues("Cepat lost a few animals",
                            "reading lookup 'Cepa't' returned no key.") == []


class TestTheCorpusIsWalkedOncePerRun:
    """`expand` builds the corpus index, some seconds' work, when not given one. A
    dropped `idx=` argument breaks nothing else, so the builds are counted."""

    def _count_builds(self, monkeypatch) -> list:
        """Every real call to `lookup.index`, however reached."""
        import harness.lookup as lookup

        builds: list[int] = []

        def counted(root, exclude=None, over="confirmed"):
            builds.append(1)
            return LEX

        monkeypatch.setattr(lookup, "index", counted)
        return builds

    def test_five_lines_carrying_handles_walk_once(self, monkeypatch):
        from harness.proposal_check import _handle_issues, _lexicon_loader

        builds = self._count_builds(monkeypatch)
        loader = _lexicon_loader(Path("."), ())
        for _ in range(5):
            _handle_issues("2", {"as_typed": "the noun {taka'lhi_n}"},
                           nfd("the noun takaˊlhɪn"), Path("."), loader)
        assert builds == [1], f"walked {len(builds)} times for five lines"

    def test_a_loader_nobody_uses_never_walks(self, monkeypatch):
        from harness.proposal_check import _lexicon_loader

        builds = self._count_builds(monkeypatch)
        _lexicon_loader(Path("."), ())
        assert builds == []
