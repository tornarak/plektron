"""The figure section of `config/zones.json`, and the keyboard it shares.

Zone types, figure types and actions draw on one keyboard. A key bound twice would
fire only one of its jobs, so the loader refuses it.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness import zones_config as zc
from harness.zones_config import ConfigError

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"


def _write(root: Path, mutate) -> Path:
    # The composed config, not the text's own file: the figure track is the
    # workspace tier's, and the text's tier holds only its geometry.
    cfg = zc.raw_config(PROJECT)
    mutate(cfg)
    p = root / zc.CONFIG
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return root


def test_the_shipped_config_declares_both_figure_types():
    cfg = zc.load_config(PROJECT)
    assert [t["label"] for t in zc.fig_types(cfg)] == [
        "GraphicZone", "GraphicZone-FigDesc"]


def test_a_figure_key_colliding_with_a_zone_type_is_refused(tmp_path):
    root = _write(tmp_path, lambda c: c["figures"]["types"][0].__setitem__(
        "key", c["types"][0]["key"]))
    with pytest.raises(ConfigError, match="two types"):
        zc.load_config(root)


def test_a_figure_key_colliding_with_an_action_is_refused(tmp_path):
    root = _write(tmp_path, lambda c: c["figures"]["types"][0].__setitem__(
        "key", c["actions"]["undo"]))
    with pytest.raises(ConfigError, match="two types|type and the"):
        zc.load_config(root)


def test_a_figure_action_colliding_with_a_zone_action_is_refused(tmp_path):
    root = _write(tmp_path, lambda c: c["figures"]["actions"].__setitem__(
        "toggle_track", c["actions"]["undo"]))
    with pytest.raises(ConfigError, match="two actions"):
        zc.load_config(root)


def test_a_figure_action_colliding_with_a_zone_type_is_refused(tmp_path):
    root = _write(tmp_path, lambda c: c["figures"]["actions"].__setitem__(
        "toggle_track", c["types"][0]["key"]))
    with pytest.raises(ConfigError, match="type and the"):
        zc.load_config(root)


def test_a_label_shared_with_the_zone_track_is_refused(tmp_path):
    """Nothing in an ALTO says which store wrote it, so the label has to."""
    root = _write(tmp_path, lambda c: c["figures"]["types"][0].__setitem__(
        "label", c["types"][0]["label"]))
    with pytest.raises(ConfigError, match="both a zone type and a figure type"):
        zc.load_config(root)


def test_auto_place_must_name_a_type_to_follow(tmp_path):
    root = _write(tmp_path, lambda c: c["figures"]["types"][1]["auto_place"].pop(
        "after"))
    with pytest.raises(ConfigError, match="names no 'after'"):
        zc.load_config(root)


def test_auto_place_carries_a_type_name_and_nothing_else(tmp_path):
    """Committing a picture hands over one corner of the caption box and asks for the
    other: an imputed height is wrong more often than right."""
    ap = zc.fig_types(zc.load_config(PROJECT))[1]["auto_place"]
    assert set(ap) == {"after"}


def test_auto_place_following_a_type_that_is_not_a_figure_is_refused(tmp_path):
    """A typo would silently arm nothing."""
    root = _write(tmp_path, lambda c: c["figures"]["types"][1][
        "auto_place"].__setitem__("after", "MainZone-P"))
    with pytest.raises(ConfigError, match="not a figure type"):
        zc.load_config(root)


def test_a_figures_section_with_no_types_is_refused(tmp_path):
    root = _write(tmp_path, lambda c: c["figures"].__setitem__("types", []))
    with pytest.raises(ConfigError, match="declares no types"):
        zc.load_config(root)


def test_a_config_with_no_figures_section_still_loads(tmp_path):
    """A corpus with no figure track omits it."""
    root = _write(tmp_path, lambda c: c.pop("figures"))
    cfg = zc.load_config(root)
    assert zc.fig_types(cfg) == []
    assert zc.fig_warnings(cfg, [{"label": "GraphicZone-FigDesc"}]) == []
