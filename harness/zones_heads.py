"""The running head by its own words: `harness zones heads`.

A segmenter knows a running head by where it stands and how it looks, and a book by another
printer moves it: on 329 of 451 pages of Jesup Volume I it was called a heading, or cut in two
(2027-01-01). The book prints the same few heads on every page, so `config/zones.json` lists
them (`running_heads`) and the page's first drafted lines say where one stands.

The output is the machine's, `mz/zones/`, with this rule as its last producer. `place` is pure.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path
from statistics import median

from . import provenance
from . import zones as zmod
from . import zones_config as zc
from .lines import alto_for_lines, page_lines
from .paths import verdict_path
from .refs import norm_ref

HEAD = "RunningTitleZone"
RULE_VERSION = "1"
OCR_STORE = "mz/ocr"
#: How much of a listed head a drafted one must have: the draft misreads a letter or two.
LIKE = 0.85
#: A head of fewer letters is also a heading (`APPENDIX`), and wants its page number beside it.
LONG = 16
#: A title is set larger than the text, and a running head smaller: in heights of the page's lines.
TALL = 1.25
#: How many rows from the top one may be: a speck may be boxed above it.
ROWS = 3


def _letters(s: str) -> str:
    return re.sub(r"[^A-ZÆŒ]", "", (s or "").upper())


def rows_of(lines: list[dict]) -> list[list[dict]]:
    """The drafted lines as printed rows, top first: a head and its number may be two lines."""
    out: list[list[dict]] = []
    for ln in sorted((r for r in lines if r.get("height")), key=lambda r: r["vpos"]):
        mid = ln["vpos"] + ln["height"] / 2
        if out and abs(mid - (out[-1][0]["vpos"] + out[-1][0]["height"] / 2)) \
                < min(ln["height"], out[-1][0]["height"]) / 2:
            out[-1].append(ln)
        else:
            out.append([ln])
    return out


def head_row(lines: list[dict], heads: list[str]) -> tuple[int, int, float, float] | None:
    """The top and bottom of the page's running head, the bottom of the row over it and the top of
    the row under it, or None where it has none."""
    rows, usual = rows_of(lines), median(r["height"] for r in lines if r.get("height")) \
        if any(r.get("height") for r in lines) else 0
    for i, row in enumerate(rows[:ROWS]):
        said = " ".join(r.get("text") or "" for r in sorted(row, key=lambda r: r["hpos"]))
        got = _letters(said)
        tall = max(r["height"] for r in row) > TALL * usual
        for head, h in zip(heads, map(_letters, heads), strict=True):
            numbered = len(re.findall(r"\d", said)) > len(re.findall(r"\d", head))
            # With no number beside it, a short one or a large one is the chapter's own title
            # (Jesup Volume I, 1-021: OPERATIONS OF THE EXPEDITION IN 1897).
            if (SequenceMatcher(None, got, h, autojunk=False).ratio() >= LIKE
                    and (numbered or (len(h) >= LONG and not tall))):
                return (min(r["vpos"] for r in row),
                        max(r["vpos"] + r["height"] for r in row),
                        max((r["vpos"] + r["height"] for r in rows[i - 1]), default=0)
                        if i else float("-inf"),
                        min((r["vpos"] for r in rows[i + 1]), default=0)
                        if i + 1 < len(rows) else float("inf"))
    return None


def place(zones: list[dict], lines: list[dict], heads: list[str],
          column: dict | None = None) -> list[dict] | None:
    """The bands with one running head over its row and no other band on it. None where the
    page has no head, or its bands say so already. `column` is where the page's column sits, for
    one the machine drew no band on: a page that is all picture (Jesup Volume I, 4-084)."""
    at = head_row(lines, heads)
    if at is None or not (zones or column):
        return None
    top, foot, over, under = at
    # And a slice of the white round it, which holds no line of its own (1-028, 1-030).
    on = [z for z in zones if min(z["y1"], foot) - max(z["y0"], top) > (z["y1"] - z["y0"]) / 2
          or (z["y0"] >= over and z["y1"] <= under)]
    if len(on) == 1 and on[0]["label"] == HEAD and on[0]["y0"] <= top and on[0]["y1"] >= foot:
        return None
    rest = [dict(z) for z in zones if z not in on]
    # A band that only runs into the row is a neighbour's, and stops at it.
    for z in rest:
        if z["y0"] < foot < z["y1"]:
            z["y0"] = foot
        elif z["y0"] < top < z["y1"]:
            z["y1"] = top
    below = min((z["y0"] for z in rest if z["y0"] >= foot), default=None)
    y1 = max([foot, *(z["y1"] for z in on)])
    x = (on or zones or [column])[0]
    return sorted([{"label": HEAD, "x0": x["x0"], "x1": x["x1"],
                    "y0": min([top, *(z["y0"] for z in on)]),
                    "y1": y1 if below is None else max(foot, min(y1, below))},
                   *rest], key=lambda z: z["y0"])


def settle(ref: str, root: Path, cfg: dict, commit: bool = False) -> dict:
    """One page's row of the report; its `mz/zones/` file written again under `commit`."""
    ref = norm_ref(ref)
    row = {"ref": ref, "was": "", "now": "", "skipped": ""}
    src, ocr = zmod.alto_for(ref, root, zmod.MZDIR), alto_for_lines(ref, root, OCR_STORE)
    if not src.exists() or not ocr.exists():
        return row | {"skipped": "no zones" if not src.exists() else "no lines"}
    if verdict_path(ref, root).exists() or any(
            zmod.alto_for(ref, root, s).exists() for s in ("gt/zones", "llm/zones")):
        return row | {"skipped": "reviewed"}
    was = zmod.read_zones(ref, root, store=zmod.MZDIR)
    column = None if was else zmod.measure_frame(ref, root, cfg)["columns"][0]
    now = place(was, page_lines(ocr, root, ref=ref), cfg["running_heads"], column)
    if now is None:
        return row
    row |= {"was": _top(was), "now": _top(now)}
    if commit:
        made = [p for p in provenance.read_producers(src) if p.step != STEP]
        tree = zmod.build_alto(ref, now, zmod.raster_size(ref, root), id_prefix="head_", root=root)
        desc = tree.getroot().find(f"{{{zmod.ALTO_NS}}}Description")
        flags = (made[-1].inputs.get("flags") if made else None)
        for i, p in enumerate([*made, provenance.Producer(
                step=STEP, label="the running head by its words", kind="rule",
                version=RULE_VERSION,
                inputs={"ocr": f"{OCR_STORE}/{ocr.name}", "ocr_sha256": provenance.digest(ocr),
                        **({} if flags is None else {"flags": flags})})]):
            desc.append(provenance.alto_processing(p, f"OCR_{i}"))
        tmp = zmod.tmp_for(src)
        tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", pretty_print=True)
        tmp.replace(src)
    return row


STEP = "harness zones heads"


def _top(zones: list[dict]) -> str:
    return " ".join(z["label"] for z in sorted(zones, key=lambda z: z["y0"])[:2])


def settle_many(refs: list[str], root: Path = Path("."), commit: bool = False,
                tick=None) -> list[dict]:
    cfg = zc.load_config(root)
    if not cfg.get("running_heads"):
        raise zc.ConfigError(f"{zc.config_path(root)} lists no `running_heads`: the heads this "
                             "book prints over its pages, as it prints them")
    out = []
    for r in refs:
        out.append(settle(r, root, cfg, commit))
        if tick:
            tick()
    return out
