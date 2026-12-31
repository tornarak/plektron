"""The figure store's writes.

A figure block's id keys the caption on it, so `save_figs` preserves ids where
`save_zones` re-mints them by position. Nothing downstream would catch a re-mint:
`harness leaf check --all` compares sets of id suffixes, and only the pairing would move.

The geometry is `1-191`'s, where a photograph sorts above every block already there.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_scan
from lxml import etree

from harness import figures as F

# Two of `1-191`'s four blocks, ids minted in geometric order, and the photograph at
# y953, not yet declared.
EXISTING = [
    {"id": "fig_1-191_001", "label": F.GRAPHIC,
     "x0": 1800, "y0": 1420, "x1": 2146, "y1": 2885},
    {"id": "fig_1-191_002", "label": F.FIGDESC,
     "x0": 400, "y0": 1680, "x1": 900, "y1": 1732},
]
PHOTOGRAPH = {"label": F.GRAPHIC, "x0": 530, "y0": 953, "x1": 2020, "y1": 1379}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_scan(tmp_path, "1-191", size=(2824, 3897))
    return tmp_path


def _by_id(root: Path, ref: str = "1-191") -> dict[str, dict]:
    return {b["id"]: b for b in F.read_blocks(F.alto_for(ref, root))}


# --- the foreign key ---------------------------------------------------------

def test_an_inserted_block_does_not_renumber_the_ones_below_it(root):
    F.save_figs("1-191", EXISTING, root)
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)

    blocks = _by_id(root)
    assert blocks["fig_1-191_001"]["vpos"] == 1420
    assert blocks["fig_1-191_002"]["vpos"] == 1680
    # The newcomer sorts first on the page and last in the numbering.
    assert blocks["fig_1-191_003"]["vpos"] == 953


def test_the_caption_still_keys_to_the_same_reading(root):
    F.save_figs("1-191", EXISTING, root)
    before = {F.zone_suffix(b["id"]) for b in F.read_blocks(F.alto_for("1-191", root))
              if b["label"] == F.FIGDESC}
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)
    after = {F.zone_suffix(b["id"]) for b in F.read_blocks(F.alto_for("1-191", root))
             if b["label"] == F.FIGDESC}
    assert before == after == {"002"}


def test_moving_a_box_keeps_its_captions_words(root):
    """A save writes the whole file anew from its boxes, so moving one could empty every
    caption on the page, and no check would fail."""
    F.save_figs("1-191", EXISTING, root)
    F.save_caption_text("1-191", root, {"002": ["Bundle of Leaf-", "Tobacco."]})
    F.save_figs("1-191", [EXISTING[0], EXISTING[1] | {"y1": 1757}], root)
    tree = etree.parse(str(F.alto_for("1-191", root)))
    caption, = (b for b in tree.iterfind(".//{*}TextBlock") if b.get("ID") == "fig_1-191_002")
    assert F.block_text(caption) == ["Bundle of Leaf-", "Tobacco."]
    assert float(caption.get("HEIGHT")) == 77


def test_dropping_a_box_that_holds_a_captions_words_has_to_be_said(root):
    F.save_figs("1-191", EXISTING, root)
    F.save_caption_text("1-191", root, {"002": ["Bundle of Leaf-Tobacco."]})
    with pytest.raises(ValueError, match="ratified caption text"):
        F.save_figs("1-191", EXISTING[:1], root)
    F.save_figs("1-191", EXISTING[:1], root, drop_text=True)
    assert list(_by_id(root)) == ["fig_1-191_001"]


def test_a_fresh_page_mints_from_one(root):
    F.save_figs("1-191", [dict(PHOTOGRAPH)], root)
    assert set(_by_id(root)) == {"fig_1-191_001"}


def test_the_mint_floor_comes_from_disk_not_from_the_batch(root):
    """A caller that drops an id must not free the number, which a caption reading may
    still name. The floor is the union of what arrived and what is on disk."""
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)      # photograph -> 003
    # Re-save without the caption and without the photograph's id.
    F.save_figs("1-191", [EXISTING[0], dict(PHOTOGRAPH)], root)
    ids = set(_by_id(root))
    assert "fig_1-191_002" not in ids       # freed, and stays freed
    assert "fig_1-191_004" in ids           # the newcomer minted past the mark


def test_removing_the_highest_block_does_not_free_its_number(root):
    """This save removes the top ordinal, so only the file on disk still knows it."""
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)      # 001 002 003
    F.save_figs("1-191", [EXISTING[0], EXISTING[1],
                          {"label": F.FIGDESC,
                           "x0": 600, "y0": 3000, "x1": 1200, "y1": 3100}], root)
    assert "fig_1-191_004" in set(_by_id(root))


def test_a_number_given_up_in_one_save_is_not_given_again_in_the_next(root):
    """What a picture shows is kept by its number (`rulings/picture_text`), so a new picture
    under an old number would be described as the one that is gone."""
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)      # 001 002 003
    F.save_figs("1-191", EXISTING, root)
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)
    assert set(_by_id(root)) == {"fig_1-191_001", "fig_1-191_002", "fig_1-191_004"}


def test_a_page_emptied_and_boxed_again_starts_past_its_old_numbers(root):
    F.save_figs("1-191", EXISTING, root)
    F.rule_none("1-191", root)
    F.save_figs("1-191", [dict(PHOTOGRAPH)], root)
    assert set(_by_id(root)) == {"fig_1-191_003"}


def test_the_numbers_of_a_models_page_are_taken_too(root):
    """The editor's first save of a page a model boxed: what the model's third picture is
    said to show is not the new one's."""
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)
    models = F.alto_for("1-191", root, "llm/fig")
    models.parent.mkdir(parents=True)
    F.alto_for("1-191", root).rename(models)
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)
    assert set(_by_id(root)) == {"fig_1-191_001", "fig_1-191_002", "fig_1-191_004"}


def test_only_a_page_that_gave_up_its_last_number_is_on_file(root):
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)
    F.save_figs("1-191", [EXISTING[1], {**PHOTOGRAPH, "id": "fig_1-191_003"}], root)
    assert not (root / "gt/fig/_spent.json").exists()
    F.save_figs("1-191", [EXISTING[1]], root)
    assert json.loads((root / "gt/fig/_spent.json").read_text()) == {"1-191": 3}


def test_a_mixed_page_mints_past_the_highest_supplied(root):
    """Legacy ids read as ordinal 0, so a fresh mint cannot collide with hex."""
    F.save_figs("1-191", [
        {"id": "eSc_textblock_ca04178c", "label": F.GRAPHIC,
         "x0": 458, "y0": 938, "x1": 2212, "y1": 2543},
        dict(PHOTOGRAPH),
    ], root)
    ids = set(_by_id(root))
    assert "eSc_textblock_ca04178c" in ids
    assert "fig_1-191_001" in ids


# --- durability --------------------------------------------------------------

def test_a_save_leaves_a_prev_and_a_journal_line(root):
    F.save_figs("1-191", EXISTING, root, stamp="2026-08-07T00:00:00+0000")
    assert not (root / "gt/fig/chukchi-1-191.xml.prev").exists()
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root,
                stamp="2026-08-07T00:00:01+0000")
    assert (root / "gt/fig/chukchi-1-191.xml.prev").exists()
    assert not (root / "gt/fig/chukchi-1-191.xml.tmp").exists()

    lines = [json.loads(ln) for ln in
             (root / "gt/fig" / F.JOURNAL).read_text().splitlines()]
    assert [ln["blocks"] for ln in lines] == [2, 3]
    assert lines[0]["labels"] == {F.GRAPHIC: 1, F.FIGDESC: 1}


def test_the_page_lands_in_train_unless_told_otherwise(root):
    F.save_figs("1-191", EXISTING, root)
    assert F.load_splits(root) == {"1-191": "train"}
    F.save_figs("1-191", EXISTING, root, split="eval")
    assert F.load_splits(root) == {"1-191": "eval"}


def test_a_split_mark_is_not_moved_by_a_later_save(root):
    F.save_figs("1-191", EXISTING, root, split="eval")
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)
    assert F.load_splits(root) == {"1-191": "eval"}


# --- the refusals ------------------------------------------------------------

def test_an_empty_page_is_refused_and_names_the_way_out(root):
    """Absence of the file already means "no figures"."""
    F.save_figs("1-191", EXISTING, root)
    with pytest.raises(ValueError) as e:
        F.save_figs("1-191", [], root)
    assert "--no-pictures" in str(e.value)


def test_a_body_zone_label_is_refused(root):
    with pytest.raises(ValueError) as e:
        F.save_figs("1-191", [{"label": "MainZone-P",
                               "x0": 300, "y0": 100, "x1": 2000, "y1": 400}], root)
    assert "gt/zones/" in str(e.value)


# --- withdrawal --------------------------------------------------------------

def test_delete_previews_before_it_commits(root):
    F.save_figs("1-191", EXISTING, root)
    out = F.delete_figs("1-191", root)
    assert out["committed"] is False
    assert F.alto_for("1-191", root).exists()
    assert out["captions_orphaned"] == 1


def test_delete_removes_the_file_and_every_mark(root):
    F.save_figs("1-191", EXISTING, root, split="eval",
                rules={"captions-lte-figures": "two captions to one plate here"})
    F.delete_figs("1-191", root, commit=True)
    assert not F.alto_for("1-191", root).exists()
    assert F.load_splits(root) == {}
    assert F.load_rule_exempt(root) == {}
    assert (root / "gt/fig/chukchi-1-191.xml.prev").exists()


def test_deleting_what_is_not_there_says_so_rather_than_raising(root):
    out = F.delete_figs("1-191", root, commit=True)
    assert out["note"] == "nothing to delete"


def test_delete_reports_the_readings_it_orphans_rather_than_touching_them(root):
    """Withdrawing geometry must not cascade into hand-read text; the count is the
    warning."""
    F.save_figs("1-191", [*EXISTING, PHOTOGRAPH], root)
    out = F.delete_figs("1-191", root, commit=True)
    assert out["captions_orphaned"] == 1
    assert not (root / "data").exists()


# --- the sidecars are this store's own ---------------------------------------

def test_the_splits_live_under_gt_fig_not_gt_zones(root):
    F.save_figs("1-191", EXISTING, root, split="eval")
    assert (root / "gt/fig/_eval.lst").exists()
    assert not (root / "gt/zones/_eval.lst").exists()


def test_a_listed_ref_need_not_name_an_existing_file(root):
    """The lists carry negatives, pages with no figures, which have no ALTO; `assemble`
    makes their empty region set."""
    F.set_split("1-048", "train", root)
    assert F.load_splits(root) == {"1-048": "train"}
    assert not F.alto_for("1-048", root).exists()


def test_eval_wins_a_contradiction(root):
    (root / "gt/fig").mkdir(parents=True, exist_ok=True)
    (root / "gt/fig/_train.lst").write_text("chukchi-1-191.xml\n")
    (root / "gt/fig/_eval.lst").write_text("chukchi-1-191.xml\n")
    assert F.load_splits(root) == {"1-191": "eval"}


def test_there_is_no_exempt_split(root):
    """Plates are where figures live; holding them out would hold out the corpus."""
    assert F.FIG_SPLITS == ("train", "eval")
    with pytest.raises(ValueError):
        F.set_split("1-191", "exempt", root)
