"""`reading corrections`: what readers get wrong, aggregated across adjudicated pages.

The diff runs over NFD characters, so a dropped mark is one row whatever word it was
dropped from. `--since` leaves out pages keyed under older rules, and names a page
with no `saved_at` rather than dropping it.
"""
from __future__ import annotations

import json
import unicodedata

from harness.review import corrections

DOT_BELOW = "̣"


def _page(root, ref, proposal, decision, saved_at="2026-08-01T00:00:00-0400"):
    d = root / "review" / ref
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.json").write_text(json.dumps(
        {"lines": {k: {"text": v} for k, v in proposal.items()}},
        ensure_ascii=False), encoding="utf-8")
    doc = {"ref": ref, "lines": {k: {"text": v, "edited": proposal.get(k) != v}
                                 for k, v in decision.items()}}
    if saved_at is not None:
        doc["saved_at"] = saved_at
    (d / "decision.json").write_text(json.dumps(doc, ensure_ascii=False),
                                     encoding="utf-8")
    return d


def _row(rep, change):
    return next((c for c in rep["changes"] if c["change"] == change), None)


def test_a_dropped_dot_below_is_an_insert_of_the_mark(tmp_path):
    """One defect on two stems is one row: an insertion of U+0323."""
    _page(tmp_path, "1-001",
          {"0": "vaˊɪrgɪt", "1": "gɪnuˊn"},
          {"0": "vaˊɪrg̣ɪt", "1": "g̣ɪnuˊn"})
    rep = corrections(tmp_path)
    row = _row(rep, f"'' -> {DOT_BELOW!r}")
    assert row is not None, [c["change"] for c in rep["changes"]]
    assert row["count"] == 2
    assert row["pages"] == "1-001"


def test_a_whole_line_rewrite_collapses_to_a_size(tmp_path):
    """Spelled out, every rewritten line would be a row nothing else can match."""
    _page(tmp_path, "1-001",
          {"0": "Eččaiˊ . . . . . . . . . . ."},
          {"0": "ᴇččaiˊ"})
    rep = corrections(tmp_path)
    assert any(c["change"].startswith("<") and "ch> -> <" in c["change"]
               for c in rep["changes"]), [c["change"] for c in rep["changes"]]


def test_an_unchanged_page_reports_zero_and_still_appears(tmp_path):
    """`by_page` is a census of pages read, not a list of pages with findings."""
    _page(tmp_path, "1-001", {"0": "abc"}, {"0": "abc"})
    rep = corrections(tmp_path)
    assert rep["pages_read"] == 1
    assert rep["changed"] == 0
    assert rep["by_page"][0]["top_change"] == ""


def test_since_excludes_an_earlier_page(tmp_path):
    _page(tmp_path, "1-001", {"0": "a'b"}, {"0": "aˊb"},
          saved_at="2026-07-30T00:00:00-0400")
    _page(tmp_path, "1-002", {"0": "gɪ"}, {"0": "g̣ɪ"},
          saved_at="2026-08-02T00:00:00-0400")
    rep = corrections(tmp_path, since="2026-07-31")
    assert rep["pages_read"] == 1
    assert [c["pages"] for c in rep["changes"]] == ["1-002"]


def test_an_unstamped_page_under_since_is_named_not_dropped(tmp_path):
    """Excluded silently, it would read as a page with nothing to report."""
    _page(tmp_path, "1-001", {"0": "gɪ"}, {"0": "g̣ɪ"}, saved_at=None)
    rep = corrections(tmp_path, since="2026-07-31")
    assert rep["pages_read"] == 0
    assert rep["skipped_unstamped"] == "1-001"


def test_no_since_reads_an_unstamped_page_normally(tmp_path):
    _page(tmp_path, "1-001", {"0": "gɪ"}, {"0": "g̣ɪ"}, saved_at=None)
    rep = corrections(tmp_path)
    assert rep["pages_read"] == 1
    assert rep["skipped_unstamped"] == ""


def test_refs_scopes_the_walk(tmp_path):
    _page(tmp_path, "1-001", {"0": "gɪ"}, {"0": "g̣ɪ"})
    _page(tmp_path, "1-002", {"0": "gɪ"}, {"0": "g̣ɪ"})
    assert corrections(tmp_path, refs=["1-002"])["pages_read"] == 1


def test_a_page_without_a_decision_is_not_read(tmp_path):
    d = tmp_path / "review" / "1-001"
    d.mkdir(parents=True)
    (d / "proposal.json").write_text('{"lines": {"0": {"text": "x"}}}',
                                     encoding="utf-8")
    assert corrections(tmp_path)["pages_read"] == 0


def test_every_cell_is_scalar_so_the_toon_table_stays_tabular(tmp_path):
    """One list-valued cell would turn the whole table into TOON's nested form, so
    `pages` is space-joined."""
    _page(tmp_path, "1-001", {"0": "gɪ"}, {"0": "g̣ɪ"})
    _page(tmp_path, "1-002", {"0": "gɪ"}, {"0": "g̣ɪ"})
    rep = corrections(tmp_path)
    for table in ("changes", "by_page"):
        for rec in rep[table]:
            for v in rec.values():
                assert isinstance(v, (str, int)), (table, rec)
    assert _row(rep, f"'' -> {DOT_BELOW!r}")["pages"] == "1-001 1-002"


def test_precomposed_input_is_normalized_before_diffing(tmp_path):
    """`set_field` writes NFD; a hand-authored proposal may not."""
    nfc = unicodedata.normalize("NFC", "ä")
    nfd = unicodedata.normalize("NFD", "ä")
    assert nfc != nfd
    _page(tmp_path, "1-001", {"0": nfc}, {"0": nfd})
    assert corrections(tmp_path)["changed"] == 0
