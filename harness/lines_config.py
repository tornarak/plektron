"""`config/lines.json`: what the line editor draws, and what every key does.

`zones_config.py`'s sibling, of the same shape. The editor hands it to the browser verbatim
as a JS literal and draws and binds from it, so a colour or a keystroke changes in the
config and nowhere else.

**Validated at load**: a dead key or an invisible layer met mid-session looks like a broken
editor. Everything checkable is refused here by name.
"""
from __future__ import annotations

import json
from pathlib import Path

CONFIG = "config/lines.json"

# The layers the drawing code asks for by name. Held here because a layer renamed in the
# file would otherwise vanish from the page in silence.
REQUIRED_LAYERS = (
    "zone", "line", "line_pick", "band", "band_next", "band_no_zone", "correction",
    "correction_selected", "drag", "ruling_line", "ruling_covered",
    "ruling_zone")

# Likewise, the actions the code dispatches on.
REQUIRED_ACTIONS = (
    "save", "delete", "rule_band", "cover_band", "withdraw_ruling", "blot",
    "list", "zoom_in", "zoom_out", "zoom_fit", "frame_band",
    "prev_page", "next_page", "cancel")

REQUIRED_VIEW = (
    "zoom_step", "zoom_min", "zoom_max", "frame_zoom",
    "min_draw_w", "min_draw_h", "ruling_pad_px")


class ConfigError(ValueError):
    """A malformed config. A `ValueError`, as `zones_config.ConfigError` must be too, so
    that both editors' configs are caught alike."""


def config_path(root: Path = Path(".")) -> Path:
    """The text's own config if it holds one, else its workspace's
    (`layout.shared`). The editor's colours and keys describe the tool, not a
    book, so the workspace holds the one copy every text reads."""
    from .layout import shared
    return shared(Path(root), CONFIG)


def load_config(root: Path = Path(".")) -> dict:
    """Parse, validate and return the config. Raises `ConfigError` on anything
    the editor could not honour."""
    p = config_path(root)
    if not p.exists():
        raise ConfigError(f"no line config at {p} — expected {CONFIG}")
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"{p}: {e}") from e

    layers = cfg.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ConfigError(f"{p}: 'layers' must be a non-empty list")
    seen: set[str] = set()
    for lay in layers:
        name = lay.get("name")
        if not name:
            raise ConfigError(f"{p}: a layer is missing 'name': {lay!r}")
        if name in seen:
            raise ConfigError(f"{p}: duplicate layer {name!r}")
        seen.add(name)
        if "fill" not in lay and "stroke" not in lay:
            raise ConfigError(
                f"{p}: layer {name!r} sets neither 'fill' nor 'stroke' — it would "
                "be painted invisibly, which is worse than not painted at all")
    missing = [n for n in REQUIRED_LAYERS if n not in seen]
    if missing:
        raise ConfigError(
            f"{p}: no layer named {', '.join(missing)} — the editor paints these "
            "by name, so an absent one is a layer that silently stops drawing")

    actions = {k: v for k, v in (cfg.get("actions") or {}).items()
               if not k.startswith("_")}
    bound: dict[str, str] = {}
    for name, key in actions.items():
        # `null` or `""` is a real setting: it clears the shortcut and leaves the action
        # reachable by clicking its row in the panel.
        if key is None or key == "":
            continue
        if not isinstance(key, str):
            raise ConfigError(
                f"{p}: action {name!r} has key {key!r} — expected a "
                "KeyboardEvent.key string, or null to bind no key at all")
        # A named key takes a `Shift+` prefix. A printable one carries shift in the
        # character: KeyboardEvent.key for that press is `R`, so `Shift+r` would never
        # fire. Same rule as the zone editor's.
        if key.startswith("Shift+"):
            bare = key[len("Shift+"):]
            if len(bare) < 2:
                raise ConfigError(
                    f"{p}: action {name!r} binds {key!r}, but the shift of a "
                    f"printable key is already in the character — write "
                    f"{bare.upper()!r}")
        if key in bound:
            raise ConfigError(
                f"{p}: key {key!r} is bound to two actions, {bound[key]!r} and "
                f"{name!r} — one of them would silently never fire")
        bound[key] = name
    absent = [a for a in REQUIRED_ACTIONS if a not in actions]
    if absent:
        raise ConfigError(
            f"{p}: no entry for {', '.join(absent)} — the editor dispatches these "
            "by name and lists them as controls, so a missing one is a control "
            "that vanishes from the tool. To take a shortcut off the keyboard "
            "while keeping the action, set its key to null rather than deleting "
            "the entry")

    view = cfg.get("view") or {}
    for field in REQUIRED_VIEW:
        if not isinstance(view.get(field), int | float):
            raise ConfigError(f"{p}: view.{field} must be a number")
    if view["zoom_step"] <= 1:
        raise ConfigError(
            f"{p}: view.zoom_step must be greater than 1 — at 1 every zoom key "
            "is a no-op, and below it they trade places")
    if view["zoom_min"] >= view["zoom_max"]:
        raise ConfigError(f"{p}: view.zoom_min must be below view.zoom_max")
    return cfg


def layer_css(cfg: dict) -> str:
    """The overlay's stylesheet, generated from the config, the one place a colour is
    named."""
    out = []
    for lay in cfg["layers"]:
        sel = f'#ov .ly-{lay["name"]}'
        decl = [f'fill:{lay.get("fill", "none")}',
                f'stroke:{lay.get("stroke", "none")}',
                f'stroke-width:{lay.get("width", 1)}']
        if lay.get("dash"):
            decl.append(f'stroke-dasharray:{lay["dash"]}')
        if lay.get("opacity") is not None:
            decl.append(f'opacity:{lay["opacity"]}')
        out.append(sel + "{" + ";".join(decl) + "}")
        if lay.get("hover"):
            out.append(f'{sel}:hover{{fill:{lay["hover"]}}}')
    return "\n".join(out) + "\n"
