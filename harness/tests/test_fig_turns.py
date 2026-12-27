"""A picture printed sideways, and the quarter turn that stands it up.

The record is ALTO's own `ROTATION` on the picture's block, set by a human in `zones
edit`. A caption on its side only suggests a turn: `1-154`'s fig. 35 is a sideways
caption beside an upright drawing.

A turn changes the crop and how wide the reading view draws it, never the page raster.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from conftest import PROJECT, write_captions, write_scan, write_zones

from harness import figures as F
from harness import zones_config as zc

G, D = F.GRAPHIC, F.FIGDESC

# `1-227`'s lower-left plate and its caption, as the store holds them: the
# picture 1026 wide, the caption a strip 96 wide set on its side to its right.
PIC = {"id": "fig_1-227_006", "label": G, "x0": 209, "y0": 2032, "x1": 1235, "y1": 3381}
CAP = {"id": "fig_1-227_008", "label": D, "x0": 1236, "y0": 2142, "x1": 1332, "y1": 3370}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_scan(tmp_path, "1-227", size=(2781, 3866))
    return tmp_path


def _rotation(root: Path, block_id: str) -> str | None:
    from lxml import etree
    tree = etree.parse(str(F.alto_for("1-227", root)))
    return next(b.get("ROTATION") for b in tree.iter("{*}TextBlock")
                if b.get("ID") == block_id)


# --- the record ----------------------------------------------------------------

def test_a_turn_is_written_as_alto_rotation(root):
    F.save_figs("1-227", [PIC | {"turn": 90}, CAP], root)
    assert _rotation(root, PIC["id"]) == "90"
    assert F.turns("1-227", root) == {PIC["id"]: 90}


def test_nobody_having_ruled_and_ruled_upright_are_different(root):
    """Absent is a question still open; 0 is a human's answer. Both crop alike."""
    F.save_figs("1-227", [PIC, CAP], root)
    assert F.turns("1-227", root) == {}
    F.save_figs("1-227", [PIC | {"turn": 0}, CAP], root)
    assert F.turns("1-227", root) == {PIC["id"]: 0}


def test_a_geometry_save_carries_the_turn_it_does_not_mention(root):
    """`extend_to_rects` and every other geometry-only caller sends no `turn` key."""
    F.save_figs("1-227", [PIC | {"turn": 90}, CAP], root)
    F.save_figs("1-227", [PIC | {"x1": 1240}, CAP], root)
    assert F.turns("1-227", root) == {PIC["id"]: 90}


def test_a_turn_of_none_takes_the_ruling_back(root):
    F.save_figs("1-227", [PIC | {"turn": 90}, CAP], root)
    F.save_figs("1-227", [PIC | {"turn": None}, CAP], root)
    assert F.turns("1-227", root) == {}


@pytest.mark.parametrize("bad", [
    PIC | {"turn": 45},
    CAP | {"turn": 90},
], ids=["not-a-quarter", "on-a-caption"])
def test_a_save_refuses_a_turn_it_cannot_mean(root, bad):
    others = [b for b in (PIC, CAP) if b["id"] != bad["id"]]
    with pytest.raises(ValueError, match="turn"):
        F.save_figs("1-227", [bad, *others], root)


def test_check_errors_on_a_rotation_the_crop_cannot_draw(root):
    F.save_figs("1-227", [PIC, CAP], root)
    p = F.alto_for("1-227", root)
    p.write_text(p.read_text(encoding="utf-8").replace(
        f'ID="{PIC["id"]}"', f'ID="{PIC["id"]}" ROTATION="45"'), encoding="utf-8")
    rules = [e["rule"] for e in F.validate_fig_page("1-227", root, zc.load_config(PROJECT))["errors"]]
    assert rules == ["bad-turn"]


# --- the suggestion --------------------------------------------------------------

def test_a_sideways_caption_to_the_right_suggests_a_quarter_clockwise(root):
    F.save_figs("1-227", [PIC, CAP], root)
    hint = F.suggest_turns("1-227", root)
    assert hint[PIC["id"]]["turn"] == 90


def test_a_caption_below_suggests_nothing(root):
    below = {"id": "fig_1-227_008", "label": D,
             "x0": 209, "y0": 3400, "x1": 1235, "y1": 3460}
    F.save_figs("1-227", [PIC, below], root)
    assert F.suggest_turns("1-227", root) == {}


def test_a_suggestion_is_never_written(root):
    F.save_figs("1-227", [PIC, CAP], root)
    F.suggest_turns("1-227", root)
    F.turn_census(["1-227"], root)
    assert F.turns("1-227", root) == {}


def test_the_census_says_how_ruling_and_suggestion_stand(root):
    F.save_figs("1-227", [PIC, CAP], root)
    rep = F.turn_census(["1-227"], root)
    assert (rep["open"], rep["open_refs"]) == (1, ["1-227"])
    F.save_figs("1-227", [PIC | {"turn": 90}, CAP], root)
    assert F.turn_census(["1-227"], root)["agrees"] == 1
    F.save_figs("1-227", [PIC | {"turn": 0}, CAP], root)
    rep = F.turn_census(["1-227"], root)
    assert rep["differs"] == 1 and rep["open_refs"] == [], (
        "a human ruling against the caption closes the question; it is listed, "
        "not overruled")


# --- the crop ------------------------------------------------------------------

def test_a_turned_picture_is_cut_then_stood_upright(tmp_path):
    """The bar of ink is along the box's left edge, which is the picture's top on a plate
    turned a quarter anticlockwise."""
    from PIL import Image
    write_scan(tmp_path, "1-227", size=(2781, 3866),
               ink=((PIC["x0"], PIC["y0"], PIC["x0"] + 40, PIC["y1"]),))
    F.save_figs("1-227", [PIC | {"turn": 90}, CAP], tmp_path)
    rec = F.write_crops("1-227", tmp_path / "out", tmp_path)[0]
    assert rec["turn"] == 90
    with Image.open(tmp_path / "out" / rec["name"]) as im:
        w, h = PIC["x1"] - PIC["x0"], PIC["y1"] - PIC["y0"]
        assert im.size == (h, w), "a quarter turn swaps the sides"
        assert im.getpixel((h // 2, 10)) < 128, "the ink is along the top"
        assert im.getpixel((h // 2, w - 10)) > 128
    from harness import provenance
    made = provenance.read_producer(tmp_path / "out" / rec["name"])
    assert made is not None and made.inputs["turn"] == "90", (
        "the crop names the turn it was cut with")


def test_a_turn_change_recuts_the_crop(root):
    """The save rewrites the ALTO, which is one of the crop's two inputs."""
    import os
    F.save_figs("1-227", [PIC, CAP], root)
    out = root / "out"
    F.write_crops("1-227", out, root)
    crop = out / "chukchi-1-227-006.png"
    os.utime(crop, (1, 1))
    F.save_figs("1-227", [PIC | {"turn": 90}, CAP], root)
    assert F.write_crops("1-227", out, root)[0]["written"]


def test_a_models_picture_is_turned_and_its_crop_names_the_models_store(tmp_path):
    """Under `figures_publish`: `leaves.publish` writes the turn into `llm/fig/`."""
    import json

    from harness import provenance
    from harness.layout import _project
    from harness.readings import LLM_FIGS
    write_scan(tmp_path, "1-227", size=(2781, 3866))
    F.save_figs("1-227", [PIC | {"turn": 90}, CAP], tmp_path)
    model = F.alto_for("1-227", tmp_path, LLM_FIGS)
    model.parent.mkdir(parents=True)
    F.alto_for("1-227", tmp_path).rename(model)
    p = tmp_path / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text("utf-8")) | {
        "figures_publish": {"ruling": "x", "sample": 0.1, "max_error": 0.1}}),
        encoding="utf-8")
    _project.cache_clear()
    rec = F.write_crops("1-227", tmp_path / "out", tmp_path)[0]
    assert rec["turn"] == 90
    made = provenance.read_producer(tmp_path / "out" / rec["name"])
    assert made is not None and made.inputs["store"] == LLM_FIGS


# --- the reading view's width ------------------------------------------------------

def test_a_turned_picture_is_as_wide_as_its_box_is_tall(tmp_path):
    write_scan(tmp_path, "1-154", size=(2824, 3897))
    write_zones(tmp_path, "1-154", [("MainZone-P", 400, 900)], x0=800, x1=2578)
    write_captions(tmp_path, {})
    pic = {"id": "fig_1-154_001", "label": G, "x0": 900, "y0": 1000,
           "x1": 1100, "y1": 1889}
    F.save_figs("1-154", [pic], tmp_path)
    flat = F.layout("1-154", tmp_path)["figures"][0]
    F.save_figs("1-154", [pic | {"turn": 90}], tmp_path)
    turned = F.layout("1-154", tmp_path)["figures"][0]
    assert flat["parts"][0]["width_frac"] == round(200 / 1778, 4)
    assert turned["parts"][0]["width_frac"] == round(889 / 1778, 4)
    assert turned["width_frac"] == turned["parts"][0]["width_frac"]
    assert turned["left_frac"] == flat["left_frac"], "where the page put it stays"


# --- the editor ----------------------------------------------------------------

def test_the_editor_is_handed_the_ruling_and_the_hint_apart(root):
    from harness import zones_ui as ui
    F.save_figs("1-227", [PIC, CAP], root)
    st = ui.page_state("1-227", root, zc.load_config(PROJECT))
    pic = next(f for f in st["figs"] if f["id"] == PIC["id"])
    assert pic["turn"] is None and pic["turn_hint"]["turn"] == 90
    cap = next(f for f in st["figs"] if f["id"] == CAP["id"])
    assert cap["turn"] is None and cap["turn_hint"] is None


def test_an_editor_save_sends_the_turn_and_drops_a_captions(root):
    from harness import zones_ui as ui
    F.save_figs("1-227", [PIC, CAP], root)
    ui._save_figs({"fig_ids": "gt", "figs": [PIC | {"turn": 90},
                                             CAP | {"turn": None}]},
                  "1-227", root, zc.load_config(PROJECT))
    assert F.turns("1-227", root) == {PIC["id"]: 90}
