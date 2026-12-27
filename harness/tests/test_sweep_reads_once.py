"""A sweep reads each store once, and the matcher tries a shared beginning once.

Both were rebuilt or retried per page and nothing failed: the pages were right and
a run took nine times as long. So these count reads, never seconds.
"""
from __future__ import annotations

import random
import re
from collections import Counter

import pytest

from harness import entities, rulings, zones
from harness import generate as gen
from harness.tests.test_generate import lines_at
from harness.tests.test_generate import stores as write_stores

REFS = ("1-021", "1-022", "1-023")
RULINGS = ("languages", "languages_here", "blocks", "patches", "errata",
           "transpositions", "occurrences", "seams", "note_runovers")


@pytest.fixture
def reads(tmp_path, monkeypatch) -> Counter:
    for ref in REFS:
        write_stores(tmp_path, ref, [("MainZone-P", lines_at(["They went home."]))])
    n: Counter = Counter()

    def count(mod, name):
        real = getattr(mod, name)

        def spy(*a, **k):
            n[name] += 1
            return real(*a, **k)
        monkeypatch.setattr(mod, name, spy)

    for name in RULINGS:
        count(rulings, name)
    count(zones, "load_splits")
    return n


def test_building_a_page_reads_no_store_the_sweep_already_holds(tmp_path, reads):
    shared = gen.stores(tmp_path)
    gen.build(REFS[0], tmp_path, shared)          # the book's own lazy first reads
    reads.clear()
    for ref in REFS[1:]:
        gen.build(ref, tmp_path, shared)
    assert dict(reads) == {}


def test_shared_stores_do_not_change_the_page(tmp_path, reads):
    shared = gen.stores(tmp_path)
    for ref in REFS:
        assert gen.build(ref, tmp_path, shared) == gen.build(ref, tmp_path)


# ------------------------------------------------------------- the name matcher

def _flat(forms) -> re.Pattern:
    """The rule spelled the plain way: every form its own branch, longest first."""
    alts = [r"\s+".join("-?".join(re.escape(c) for c in w) for w in f.split())
            for f in sorted(forms, key=len, reverse=True)]
    return re.compile(entities._BEFORE + "(?:" + "|".join(alts) + ")" + entities._AFTER)


FORMS = ("Jesup", "Jesup Expedition", "Jesup North Pacific Expedition", "Chukchee",
         "Chukchi", "Chuk", "Sredne-Kolymsk", "SredneKolymsk", "St. Lawrence",
         "St. Lawrence Island", "reindeer", "reindeer-breeder", "Rein", "a", "a-b",
         "ab", "a b", "Keˊlet", "Ke", "qaˊa")


def test_a_beginning_several_names_share_is_tried_once():
    pat = entities._pattern(("Chukchee", "Chukchi", "Chukotka"))
    assert pat.pattern.count("C") == 1


def test_the_grouped_pattern_matches_as_the_flat_one_does():
    grouped, flat = entities._pattern(FORMS), _flat(FORMS)
    rng = random.Random(4)
    bits = [*FORMS, " ", "\n", "-", "-\n", ".", "s", "Chuk-", "chee", "North", "’", "²"]
    for _ in range(4000):
        text = "".join(rng.choice(bits) for _ in range(rng.randint(1, 9)))
        assert [m.span() for m in grouped.finditer(text)] == \
            [m.span() for m in flat.finditer(text)], text


def test_no_names_is_no_pattern():
    assert entities._pattern(()) is None


# ------------------------------------------------------------- the other sweeps

def test_a_census_reads_an_entity_file_once(tmp_path, monkeypatch):
    """The reading view checks every store file on every page it serves, because an
    editor may be writing one. A census is one walk, and it was a million reads."""
    from pathlib import Path

    from harness.tests.test_generate import entry
    from harness.web.edition import figref_census

    entry(tmp_path, "river:anadyr", canonical="Anadyr", aliases=[("Anadyr", True)])
    for ref in REFS:
        write_stores(tmp_path, ref, [("MainZone-P", lines_at(["See Fig. 1."]))])
        gen.generate(ref, tmp_path)
    n: Counter = Counter()
    real = Path.read_bytes

    def spy(self):
        n[self.name] += 1
        return real(self)
    monkeypatch.setattr(Path, "read_bytes", spy)
    figref_census(tmp_path, list(REFS))
    assert n["anadyr.md"] == 1


def test_a_word_the_book_repeats_is_judged_once(tmp_path, monkeypatch):
    from harness import detectors

    write_stores(tmp_path, REFS[0], [("MainZone-P", lines_at(
        ["the Keˊlet and the Keˊlet,", "the men and the Keˊlet."]))])
    judged: Counter = Counter()
    real = detectors.bears_inventory

    def spy(tok, rules):
        judged[tok] += 1
        return real(tok, rules)
    monkeypatch.setattr(detectors, "bears_inventory", spy)
    got = detectors.native_corpus_context(tmp_path)
    assert [r["token"] for r in got] == ["Keˊlet"] * 3
    assert judged["the"] == 1 and max(judged.values()) <= 2   # with and without a comma


def test_the_manifest_is_found_once_and_not_per_file_name(tmp_path, monkeypatch):
    from pathlib import Path

    from harness import layout

    layout.stem(tmp_path)
    monkeypatch.setattr(Path, "resolve", lambda self, **k: pytest.fail("looked again"))
    assert layout.stem(tmp_path) == "chukchi"


def test_a_page_with_no_phrase_does_not_read_the_phrase_rows(tmp_path, reads):
    from harness.context import build_context
    from harness.validate import validate

    gen.generate(REFS[0], tmp_path)
    ctx = build_context(REFS[0], tmp_path)
    reads.clear()
    validate(gen.gen_path(REFS[0], tmp_path), ctx)
    assert reads["languages"] == 0


def test_a_held_book_is_checked_once(tmp_path, monkeypatch):
    """Asking whether a book has changed costs 10 ms, and a sweep asked per page."""
    from harness import text

    write_stores(tmp_path, REFS[0], [("MainZone-P", lines_at(["They went home."]))])
    n: Counter = Counter()
    real = text._stamps
    monkeypatch.setattr(text, "_stamps", lambda root: (n.update(["stamp"]), real(root))[1])
    with text.held():
        first = text.book(tmp_path)
        assert text.book(tmp_path) is first and n["stamp"] == 1
    text.book(tmp_path)
    assert n["stamp"] == 2


def test_the_reading_views_snapshot_holds_the_book_too(tmp_path, monkeypatch):
    from harness import text
    from harness.web.cache import frozen

    n: Counter = Counter()
    real = text._stamps
    monkeypatch.setattr(text, "_stamps", lambda root: (n.update(["stamp"]), real(root))[1])
    with frozen():
        text.book(tmp_path)
        text.book(tmp_path)
    assert n["stamp"] == 1


def test_a_plates_captions_do_not_each_read_every_entity(tmp_path, monkeypatch):
    from harness.tests.test_generate import entry
    from harness.web import stores as web

    entry(tmp_path, "river:anadyr", canonical="Anadyr", aliases=[("Anadyr", True)])
    n: Counter = Counter()
    real = entities.parse
    monkeypatch.setattr(entities, "parse",
                        lambda *a, **k: (n.update(["parse"]), real(*a, **k))[1])
    for _ in range(3):
        web.captions_html("1-049", tmp_path, "/edition")
    assert n["parse"] <= 1


def test_the_native_words_are_kept_until_what_they_are_read_off_changes(tmp_path, monkeypatch):
    """The text, and beside it a reading's list of the words that say nothing themselves."""
    import json

    from harness import detectors
    write_stores(tmp_path, REFS[0], [("MainZone-P", lines_at(["the Keˊlet and pilak"]))])
    n: Counter = Counter()
    real = detectors._native_rows
    monkeypatch.setattr(detectors, "_native_rows",
                        lambda *a: (n.update(["built"]), real(*a))[1])

    def words() -> list[str]:
        return [r["token"] for r in detectors.native_corpus_context(tmp_path)]
    assert words() == words() == ["Keˊlet"] and n["built"] == 1
    p = tmp_path / "review" / REFS[0] / "proposal.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"lines": {"0": {"text": "the Keˊlet and pilak",
                                             "native": "pilak"}}}), encoding="utf-8")
    assert words() == ["Keˊlet", "pilak"] and n["built"] == 2
    write_stores(tmp_path, REFS[0], [("MainZone-P", lines_at(["the Keˊlet"]))])
    assert words() == ["Keˊlet"] and n["built"] == 3
