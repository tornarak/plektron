"""Shared fixtures — chiefly: **encode each distinct test raster once.**

The zones suite was 24 s of a 27 s run, and none of it was the logic. A page here
is 2824x3897, and PIL takes ~76 ms to PNG-encode one; writing bytes that are
already encoded takes ~0.5 ms. Every test that touched a page paid the encode
again, for a raster byte-identical to the last one.

So the encode is memoized on its arguments and the tests write the cached bytes.
Nothing about what is on the page changes — `_png` is a pure function of `(mode,
size, ink)` and the file on disk is byte-for-byte what `Image.new(...).save(...)`
produced before — which is the property that makes this a speed change and not a
test change.

**Full page dimensions are kept, deliberately.** Shrinking the raster would be a
bigger win still and would quietly invalidate the suite: the column anchor is
calibrated in pixels (`min_run_px`, `min_run_share`, a 1778 px measure), zone
geometry is checked against `width_tolerance_px`, and `min_zone_h_px` is 30. A
test page that is not the size of a real page tests thresholds against a page
those thresholds were never written for.
"""
from __future__ import annotations

import json
import os
from functools import cache
from io import BytesIO
from pathlib import Path

import pytest

A4_300 = (2824, 3897)


@cache
def _png(mode: str, size: tuple[int, int], ink: tuple[tuple[int, int, int, int], ...]
         ) -> bytes:
    """One encoded page. Cached for the session on exactly what it depends on.

    `ink` is a tuple of filled `(x0, y0, x1, y1)` rectangles — a tuple rather than
    a list because it is part of the cache key, and hashability is what makes the
    memo correct rather than merely convenient.
    """
    from PIL import Image, ImageDraw

    im = Image.new(mode, size, 255 if mode == "L" else "white")
    if ink:
        dr = ImageDraw.Draw(im)
        black = 0 if mode == "L" else "black"
        for box in ink:
            dr.rectangle(list(box), fill=black)
    buf = BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def write_png(path: Path, size: tuple[int, int] = A4_300, mode: str = "L",
              ink: tuple[tuple[int, int, int, int], ...] = ()) -> Path:
    """Materialize a page. The write is ~0.5 ms; the encode happened once."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_png(mode, tuple(size), tuple(ink)))
    return path


#: The repo, and the one text in it the live-store tests read.
REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"
WORKSPACE = PROJECT.parent

# **Inside the text's stores, as a person runs the harness**, so that a library
# call left at its default `root` and a test's bare `config/zones.json` mean this
# text and not whatever directory pytest happened to start in.
os.chdir(PROJECT)


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_setupnodes(config, specs):
    """Start each xdist worker where the run was invoked, not in `PROJECT`.

    A worker resolves its arguments against the directory it starts in. The
    controller has already taken the `chdir` above, so `harness/tests` meant
    `PROJECT/harness/tests` and the run collected nothing. Each worker takes the
    `chdir` itself when it imports this file.
    """
    os.chdir(config.invocation_params.dir)


#: The Jesup workspace's keying rules, which every fixture text is keyed against:
#: a fixture is a page of *The Chukchee* unless it says otherwise, and a text with
#: no rules written down is refused by `keying.rules`, rightly.
JESUP_KEYING = Path(__file__).resolve().parents[2] / "jesup" / "config" / "keying.json"
JESUP_KEYBOARD = JESUP_KEYING.with_name("keyboard.json")


def write_project(root: Path, stem: str = "chukchi") -> Path:
    """`root` as a text's stores: the manifest every store read starts from, and
    the keying rules its gates read, the review keyboard and the lexicon key table.
    A fixture text has no workspace, so they sit in its own `config/` as its base."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "project.json").write_text(json.dumps({
        "stem": stem,
        "parts": [{"n": 1, "pdf": " Part I "}, {"n": 2, "pdf": " Part II "},
                  {"n": 3, "pdf": " Part III "}],
    }) + "\n", encoding="utf-8")
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "keying.json").write_text(
        JESUP_KEYING.read_text(encoding="utf-8"), encoding="utf-8")
    for name in ("keyboard.json", "handle.json"):
        (root / "config" / name).write_text(
            JESUP_KEYING.with_name(name).read_text(encoding="utf-8"), encoding="utf-8")
    return root


def chukchi_zone_config() -> dict:
    """*The Chukchee*'s zone config as the loader sees it: its own tier composed
    over the workspace's. Neither file alone is a whole config any more, so a
    fixture copying the text's file would hand the loader a column with no
    types."""
    from harness.zones_config import raw_config

    return raw_config(PROJECT)


def write_zone_config(root: Path, cfg: dict | None = None) -> Path:
    """`root`'s `config/zones.json`, composed whole. A fixture text has no
    workspace, so the config sits in its own `config/` as its base."""
    (root / "config").mkdir(parents=True, exist_ok=True)
    p = root / "config" / "zones.json"
    p.write_text(json.dumps(chukchi_zone_config() if cfg is None else cfg),
                 encoding="utf-8")
    return p


def jesup_rules():
    """The Jesup rules as `keying.Rules`, for a test of a pure function that is
    handed rules rather than a root."""
    from harness import keying
    return keying.rules(Path(__file__).resolve().parents[2] / "jesup" / "bogoras-chukchi")


#: Whole-corpus `lookup.index` builds over `PROJECT` this session. The guard in
#: `test_lookup.py` reads the difference across a call, never the absolute count.
CORPUS_INDEX = {"builds": 0}


@pytest.fixture(scope="session", autouse=True)
def _memoised_corpus_index():
    """Build the real corpus's index once a session, not once per caller.

    A build walks every keyed page and costs ~5 s; `lookup`, `alphabet` and every
    other live-corpus test rebuilt it per call. The corpus does not change during
    a run, so one build is one answer.

    **Only a bare call over `PROJECT` is memoised.** `tick` is ignored, being a
    progress callback with no effect on the result. A bypass on any keyword let
    `search`'s `tick=` miss the memo silently; `test_lookup.py` now guards that.
    An explicit `exclude`, even `None` or `[]`, is built fresh: a leave-one-out
    answer is a different answer, and `TestLeaveOneOut` compares
    `exclude=None` with a bare call, which a shared memo would make one witness.
    A tmp root always goes straight through.
    """
    import harness.lookup as L
    real = L.index
    memo: dict = {}

    def build(root, *a, **k):
        # Counted here, at the real call, so a call that bypasses the memo is
        # counted too. Counting inside the memo branch made the guard vacuous.
        if Path(root).resolve() == PROJECT:
            CORPUS_INDEX["builds"] += 1
        return real(root, *a, **k)

    def index_(root=Path("."), *a, **k):
        if a or "exclude" in k or Path(root).resolve() != PROJECT:
            return build(root, *a, **k)
        if "v" not in memo:
            memo["v"] = build(root)
        return memo["v"]

    L.index = index_
    try:
        yield
    finally:
        L.index = real


@pytest.fixture(autouse=True)
def _a_text_at_tmp_path(request):
    """Every `tmp_path` root is a text's stores, as the harness requires of a root.

    `chukchi` because that is what the page files the fixtures spell are called.
    A test with no use for `tmp_path` asks for nothing here.
    """
    if "tmp_path" in request.fixturenames:
        write_project(request.getfixturevalue("tmp_path"))


def write_scan(tmp_path: Path, ref: str, size: tuple[int, int] = A4_300,
               mode: str = "L",
               ink: tuple[tuple[int, int, int, int], ...] = ()) -> Path:
    """`<tmp_path>/scans/<stem>-<ref>.png`, the layout every reader assumes."""
    return write_png(tmp_path / "scans" / f"chukchi-{ref}.png", size, mode, ink)


def write_zones(root: Path, ref: str, bands: list[tuple[str, int, int]],
                x0: int = 100, x1: int = 1800) -> Path:
    """A keyed page in `gt/zones/`: one labelled block per `(label, y0, y1)` band.

    Since the OCR ALTOs stopped carrying zone labels, a line's `zone` is derived
    by containment against this store — so a fixture that wants a running title
    or a footnote recognised as one writes the bands here, beside its ALTO.
    """
    p = root / "gt" / "zones" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    tags = "".join(f'<OtherTag ID="BT{i}" LABEL="{label}"/>'
                   for i, (label, _, _) in enumerate(bands, 1))
    blocks = "".join(
        f'<TextBlock ID="mz_{ref}_r{i}" HPOS="{x0}" VPOS="{y0}" WIDTH="{x1 - x0}" '
        f'HEIGHT="{y1 - y0}" TAGREFS="BT{i}"><Shape><Polygon POINTS="{x0} {y0} '
        f'{x1} {y0} {x1} {y1} {x0} {y1}"/></Shape></TextBlock>'
        for i, (_, y0, y1) in enumerate(bands, 1))
    p.write_text('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">'
                 f'<Tags>{tags}</Tags><Layout><Page WIDTH="2824" HEIGHT="3897">'
                 f'<PrintSpace>{blocks}</PrintSpace></Page></Layout></alto>',
                 encoding="utf-8")
    return p


def write_captions(root: Path, blocks: dict[str, str]) -> None:
    """Caption text into `gt/fig/`, keyed `"<ref>|<zone-suffix>"` as the store is.

    The store holds the caption on the FigDesc block that carries its geometry, so
    a fixture that wants one has to put it there. This used to write
    a separate markdown caption file, in five copies of the same helper — which is how a
    caption store nothing read stayed plausible for as long as it did.

    A newline in `text` is a printed line break and is preserved as one: the split
    is what `block_text` keeps, and half of what a caption fixture is testing.
    """
    from harness.figures import save_caption_text

    by_ref: dict[str, dict[str, list[str]]] = {}
    for key, text in blocks.items():
        ref, _, suffix = key.partition("|")
        by_ref.setdefault(ref, {})[suffix] = text.split("\n")
    for ref, texts in by_ref.items():
        save_caption_text(ref, root, texts)
