"""A leaf's kind on agents' word: kept apart from the editor's, under it, deleting nothing."""
from __future__ import annotations

import pytest
from conftest import write_project, write_scan

from harness import zones
from harness.pipeline import page_state

A, B, C = "1-001", "1-002", "1-003"


@pytest.fixture
def root(tmp_path):
    root = write_project(tmp_path)
    for ref in (A, B, C):
        write_scan(root, ref)
    return root


def test_an_agents_kind_counts_and_is_not_the_editors(root):
    zones.set_agents_kinds({A: "plate"}, root)
    assert zones.load_splits(root) == {A: "plate"} and zones.is_exempt(A, root)
    assert zones.own_splits(root) == {} and not zones.keyed(A, root)
    assert zones.settled_refs(root) == []
    assert not (root / "gt" / "zones" / "_plate.lst").exists()


def test_the_editors_word_stands_over_it_either_way(root):
    zones.set_agents_kinds({A: "plate", B: "blank", C: "map"}, root)
    zones.set_split(A, "cover", root)
    zones.rule_text([B], root)
    zones.set_split(C, "train", root)
    assert zones.load_splits(root) == {A: "cover", C: "train"}
    assert zones.agents_kinds(root) == {}


def test_a_write_to_the_editors_lists_never_takes_an_agents_kind_in(root):
    zones.set_agents_kinds({A: "plate"}, root)
    zones.set_splits({B: "train"}, root)
    zones.set_split(C, "eval", root)
    assert zones.own_splits(root) == {B: "train", C: "eval"}
    assert zones.agents_kinds(root) == {A: "plate"}


def test_saving_zones_on_a_leaf_an_agent_called_a_plate_keys_a_text_page(root):
    zones.set_agents_kinds({A: "plate"}, root)
    zones.save_zones(A, [{"label": "MainZone-P", "x0": 10, "y0": 10, "x1": 90, "y1": 60}],
                     root)
    assert zones.own_splits(root) == {A: "train"} and not zones.is_exempt(A, root)


def test_an_agents_kind_deletes_no_file(root):
    p = zones.alto_for(A, root, zones.MZDIR)
    p.parent.mkdir(parents=True)
    p.write_text("<alto/>", encoding="utf-8")
    zones.set_agents_kinds({A: "plate"}, root)
    assert p.exists()
    zones.set_agents_kinds({A: ""}, root)
    assert zones.load_splits(root) == {}


def test_a_leaf_ruled_text_can_be_ruled_a_plate_after_all(root):
    zones.set_split(A, "plate", root)
    zones.rule_text([A], root)
    assert zones.own_splits(root) == {} and zones.text_ruled(root) == {A}
    zones.set_split(A, "plate", root)
    assert zones.text_ruled(root) == set() and zones.own_splits(root) == {A: "plate"}


def test_the_state_of_a_page_says_whose_word_it_is_out_on(root):
    zones.set_agents_kinds({A: "plate"}, root)
    zones.set_split(B, "plate", root)
    assert [page_state(r, root)["zones"] for r in (A, B)] == ["plate?", "plate"]
    assert {page_state(r, root)["stage"] for r in (A, B)} == {"zoned-exempt"}


def test_what_watches_the_lists_watches_the_agents_too(root):
    from harness.web import stores
    want = root / "llm" / "zones" / "_plate.lst"
    assert want in stores._split_files(root)
    assert stores.leaf_kinds(root) == {}
    zones.set_agents_kinds({A: "plate"}, root)
    assert stores.leaf_kinds(root) == {A: "plate"}
