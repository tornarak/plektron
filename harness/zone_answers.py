"""What the editor has said of single zones of a page whose rest is an agent's.

`review/PP-NNN/zones_answers.json`: `{zones, notes}`. A zone is `{y0, y1, label, gone}`, named
by its place, so it stands whatever review of the page comes after it: `overlay` lays it over
the agent's zones, which give way. `gone` is a zone that is part of the one above it. `notes`
are the reviewer's notes that are dealt with, by their words.

A line the editor has answered for is a line fix of theirs (`fixes`), not one of these.
"""
from __future__ import annotations

import json
from pathlib import Path

from .lines import line_band
from .paths import review_dir
from .refs import norm_ref

NAME = "zones_answers.json"


def path(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(norm_ref(ref), root) / NAME


def load(ref: str, root: Path = Path(".")) -> dict:
    p = path(ref, root)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"zones": [],
                                                                        "notes": []}


def keep(ref: str, said: dict, root: Path) -> None:
    from .atomic import write_atomic
    p = path(ref, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps(said, ensure_ascii=False, indent=1) + "\n")


def add(said: list[dict], new: dict) -> list[dict]:
    """`said` with `new` in it, in place of what was said of the same stretch of page."""
    mid = (new["y0"] + new["y1"]) / 2
    return [a for a in said if not (a["y0"] <= mid <= a["y1"]
                                    or new["y0"] <= (a["y0"] + a["y1"]) / 2 <= new["y1"])] + [new]


def overlay(zones: list[dict], said: list[dict], lines: list[dict]) -> list[dict]:
    """The page's zones with the editor's in place of whatever stood there, those `by` them.
    What is left of a zone one cuts through stays, where it still holds a line: below, it runs
    on what stands above it. One with `fill` takes in the rest of it where that holds no line."""
    out = [dict(z) for z in zones]
    x = {k: zones[0][k] for k in ("x0", "x1")} if zones else {}
    for a in said:
        lo, hi, kept = a["y0"], a["y1"], []
        if a["gone"]:
            for z in sorted(out, key=lambda z: z["y0"]):
                if kept and lo <= (z["y0"] + z["y1"]) / 2 <= hi:
                    kept[-1] = dict(kept[-1], y1=z["y1"])
                else:
                    kept.append(z)
            out = kept
            continue
        for z in out:
            if z["y1"] <= lo or z["y0"] >= hi:
                kept.append(z)
                continue
            parts = []
            if z["y0"] < lo:
                parts.append(dict(z, y1=lo))
            if z["y1"] > hi:
                runs_on = z["y0"] < lo and z["label"] == "MainZone-P"
                parts.append({k: v for k, v in dict(
                    z, y0=hi, **({"label": "MainZone-Continued"} if runs_on else {})).items()
                    if k != "id" or z["y0"] >= lo})
            for p in parts:
                if any(line_band(r, [p]) is not None for r in lines):
                    kept.append(p)
                elif a.get("fill"):
                    lo, hi = min(lo, p["y0"]), max(hi, p["y1"])
        out = [*kept, {**x, "y0": lo, "y1": hi, "label": a["label"], "by": "editor"}]
    return sorted(out, key=lambda z: z["y0"])
