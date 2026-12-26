"""`config/lines.json` — the line editor's colours and keys, validated at load.

The same shape as `zones_config.py`. Each fault here would otherwise look like a broken
editor: a key bound twice fires only one of its jobs, and an undeclared layer is not
painted. So each is refused at load, by name.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness import lines_config as lc

REAL = json.loads(lc.config_path(Path(".")).read_text(encoding="utf-8"))


def _write(tmp_path: Path, cfg: dict) -> Path:
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "lines.json").write_text(
        json.dumps(cfg), encoding="utf-8")
    return tmp_path


def _page(tmp_path: Path, cfg: dict, ref: str = "1-048") -> str:
    """The editor page under a config, rendered through the app. It needs a zones config,
    and a raster to size the stage against."""

    from PIL import Image
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    root = _write(tmp_path, cfg)
    from conftest import write_zone_config
    write_zone_config(root)
    (root / "scans").mkdir(exist_ok=True)
    Image.new("RGB", (600, 800), "white").save(
        root / "scans" / f"chukchi-{ref}.png")

    session = {"start": ref, "store": "gt/ocr", "itinerary": [ref],
               "itinerary_name": ""}
    app = create_app(root, Sessions(root=root, by_editor={"lines": session}),
                     editor="lines")
    return TestClient(app).get(f"/lines/?ref={ref}").text


def test_the_shipped_config_loads():
    cfg = lc.load_config()
    assert {lay["name"] for lay in cfg["layers"]} >= set(lc.REQUIRED_LAYERS)
    assert set(lc.REQUIRED_ACTIONS) <= set(cfg["actions"])


def test_every_layer_the_editor_paints_is_declared():
    """The list is held in code, so a layer renamed in the file is caught."""
    names = {lay["name"] for lay in REAL["layers"]}
    assert set(lc.REQUIRED_LAYERS) <= names


def test_a_missing_layer_is_refused_by_name(tmp_path):
    cfg = json.loads(json.dumps(REAL))
    cfg["layers"] = [lay for lay in cfg["layers"] if lay["name"] != "band"]
    with pytest.raises(lc.ConfigError, match="band"):
        lc.load_config(_write(tmp_path, cfg))


def test_a_layer_that_would_paint_nothing_is_refused(tmp_path):
    """It would look like the editor failing to find anything."""
    cfg = json.loads(json.dumps(REAL))
    cfg["layers"].append({"name": "ghost"})
    with pytest.raises(lc.ConfigError, match="neither"):
        lc.load_config(_write(tmp_path, cfg))


def test_one_key_bound_twice_is_refused(tmp_path):
    cfg = json.loads(json.dumps(REAL))
    cfg["actions"]["blot"] = cfg["actions"]["save"]
    with pytest.raises(lc.ConfigError, match="two actions"):
        lc.load_config(_write(tmp_path, cfg))


def test_shift_on_a_printable_key_is_refused(tmp_path):
    """`Shift+r` names an event that never arrives: the key of that press is `R`."""
    cfg = json.loads(json.dumps(REAL))
    cfg["actions"]["withdraw_ruling"] = "Shift+r"
    with pytest.raises(lc.ConfigError, match="already in the character"):
        lc.load_config(_write(tmp_path, cfg))


def test_an_unbound_action_is_refused(tmp_path):
    cfg = json.loads(json.dumps(REAL))
    del cfg["actions"]["save"]
    with pytest.raises(lc.ConfigError, match="save"):
        lc.load_config(_write(tmp_path, cfg))


def test_a_zoom_step_of_one_is_refused(tmp_path):
    """At 1 every zoom key is a no-op."""
    cfg = json.loads(json.dumps(REAL))
    cfg["view"]["zoom_step"] = 1
    with pytest.raises(lc.ConfigError, match="zoom_step"):
        lc.load_config(_write(tmp_path, cfg))


def test_the_css_names_every_layer(tmp_path):
    css = lc.layer_css(REAL)
    for name in lc.REQUIRED_LAYERS:
        assert f".ly-{name}{{" in css


def test_a_colour_change_reaches_the_stylesheet(tmp_path):
    cfg = json.loads(json.dumps(REAL))
    for lay in cfg["layers"]:
        if lay["name"] == "band":
            lay["stroke"] = "#123456"
    assert "#123456" in lc.layer_css(cfg)


def test_the_editor_binds_what_the_config_says(tmp_path):
    """The dispatch table and the help panel both follow a rebound key."""
    cfg = json.loads(json.dumps(REAL))
    cfg["actions"]["blot"] = "B"
    html = _page(tmp_path, cfg)
    assert '"blot": "B"' in html or '"blot":"B"' in html
    assert "<kbd>B</kbd>" in html


def test_an_action_may_be_bound_to_nothing(tmp_path):
    """Off the keyboard, but still listed and clickable. A deleted entry is refused."""
    cfg = json.loads(json.dumps(REAL))
    cfg["actions"]["blot"] = None
    loaded = lc.load_config(_write(tmp_path, cfg))
    assert loaded["actions"]["blot"] is None


def test_two_cleared_bindings_do_not_collide(tmp_path):
    cfg = json.loads(json.dumps(REAL))
    cfg["actions"]["blot"] = None
    cfg["actions"]["list"] = ""
    lc.load_config(_write(tmp_path, cfg))


def test_a_cleared_action_still_renders_as_a_control(tmp_path):
    """The row is the control; unbound, it has a dash where its key would be."""
    cfg = json.loads(json.dumps(REAL))
    cfg["actions"]["blot"] = None
    html = _page(tmp_path, cfg)
    assert 'data-act="blot"' in html
    assert "kbd class=none" in html


def test_a_text_without_its_own_config_reads_its_workspaces(tmp_path):
    """The colours and keys describe the tool, not a book, so one copy sits in the
    workspace's `config/`."""
    ws = tmp_path / "ws"
    (ws / "workspace.json").parent.mkdir(parents=True)
    (ws / "workspace.json").write_text("{}", encoding="utf-8")
    _write(ws, REAL)
    text = ws / "some-text"
    text.mkdir()
    assert lc.config_path(text) == ws / "config" / "lines.json"
    assert lc.load_config(text)["actions"] == REAL["actions"]
