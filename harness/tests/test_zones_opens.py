"""`zones opens`: the speck filter, and the receipt the generator reads."""
from __future__ import annotations

import numpy as np

from harness import zones as Z


def _row(*spans: tuple[int, int], width: int = 600) -> np.ndarray:
    """One line's rows of ink: True across each `(start, end)` column span."""
    a = np.zeros((10, width), dtype=bool)
    for s, e in spans:
        a[:, s:e] = True
    return a


def test_a_lone_speck_well_clear_of_the_text_is_dropped():
    """`2-128`: three columns of dirt 117 px left of an indented line read the
    line flush. The text's own edge is what is measured."""
    assert Z._speck_lead(_row((6, 9), (125, 500))) == 119


def test_two_specks_in_a_row_are_both_dropped():
    assert Z._speck_lead(_row((0, 2), (80, 82), (200, 500))) == 200


def test_a_word_space_is_not_a_speck_gap():
    """A justified line's widest word space runs to ~60 px; a short first word
    followed by one is type, and the line's edge stays where it is."""
    assert Z._speck_lead(_row((10, 13), (70, 500))) == 0


def test_a_narrow_letter_close_to_the_next_is_type():
    """`I` is wider than 4 px at this size, and a speck has to stand clear."""
    assert Z._speck_lead(_row((10, 20), (200, 500))) == 0
    assert Z._speck_lead(_row((10, 13), (40, 500))) == 0


def test_a_blank_row_moves_nothing():
    assert Z._speck_lead(_row()) == 0


def test_the_receipt_records_what_it_measured_against(tmp_path, monkeypatch):
    """Each page carries the digest of the `gt/zones` file it was measured on,
    and the method's parameters ride in the producer, so two receipts differ
    visibly when they were made differently."""
    zf = tmp_path / "gt" / "zones" / "chukchi-1-021.xml"
    zf.parent.mkdir(parents=True)
    zf.write_text("<alto/>", encoding="utf-8")
    monkeypatch.setattr(Z, "alto_for", lambda ref, root=None, store=None: zf)
    row = {"ref": "1-021", "opens": "indented", "indent": 108, "welded": False}
    Z.write_opens([row], tmp_path, {"paragraph_split": {"indent_px": 40}}, replace=True)
    got = Z.load_opens(tmp_path)
    assert got["producer"]["kind"] == "rule"
    assert got["producer"]["indent_px"] == 40
    assert got["pages"]["1-021"]["opens"] == "indented"
    assert got["pages"]["1-021"]["zones"] == Z.zones_digest("1-021", tmp_path)


def test_a_named_page_is_merged_and_the_rest_kept(tmp_path, monkeypatch):
    zf = tmp_path / "z.xml"
    zf.write_text("<alto/>", encoding="utf-8")
    monkeypatch.setattr(Z, "alto_for", lambda ref, root=None, store=None: zf)
    a = {"ref": "1-021", "opens": "indented", "indent": 108, "welded": False}
    b = {"ref": "1-022", "opens": "no witness", "indent": None, "welded": False}
    Z.write_opens([a, b], tmp_path, {}, replace=True)
    Z.write_opens([a | {"opens": "flush to the measure"}], tmp_path, {}, replace=False)
    pages = Z.load_opens(tmp_path)["pages"]
    assert pages["1-021"]["opens"] == "flush to the measure"
    assert pages["1-022"]["opens"] == "no witness"
