"""Shared fixtures.

Encoding a page-sized PNG is slow, so each distinct test raster is encoded once and
its bytes are written wherever a test wants it.

Do not shrink the page to save more time: the column anchor, `width_tolerance_px` and
`min_zone_h_px` are thresholds in the pixels of a real page.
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
    """One encoded page. `ink` is filled `(x0, y0, x1, y1)` rectangles, a tuple because
    it is part of the cache key."""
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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_png(mode, tuple(size), tuple(ink)))
    return path


#: The repo, and the one text in it the live-store tests read.
REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"
WORKSPACE = PROJECT.parent

# Inside the text's stores, as a person runs the harness, so a default `root` and a
# bare `config/zones.json` mean this text wherever pytest was started.
os.chdir(PROJECT)


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_setupnodes(config, specs):
    """Start each xdist worker where the run was invoked, not in `PROJECT`.

    A worker resolves its arguments against the directory it starts in, and the
    controller has already taken the `chdir` above. Each worker takes it again when it
    imports this file.
    """
    os.chdir(config.invocation_params.dir)


#: The Jesup workspace's keying rules, which every fixture text is keyed against;
#: `keying.rules` refuses a text with none.
JESUP_KEYING = Path(__file__).resolve().parents[2] / "jesup" / "config" / "keying.json"
JESUP_KEYBOARD = JESUP_KEYING.with_name("keyboard.json")


def write_project(root: Path, stem: str = "chukchi") -> Path:
    """`root` as a text's stores: the manifest, the keying rules, the review keyboard
    and the lexicon key table. A fixture text has no workspace, so they sit in its own
    `config/`."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "project.json").write_text(json.dumps({
        "stem": stem,
        "prose_langs": ["en", "ru", "de", "sv", "fr", "da", "la"],
        "native_langs": ["ckt", "kpy", "ypk", "ipk", "itl", "krk", "eve", "evn", "xcv",
                         "yux", "sah"],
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
    """*The Chukchee*'s zone config as the loader sees it: its own tier composed over
    the workspace's. Neither file alone is a whole config."""
    from harness.zones_config import raw_config

    return raw_config(PROJECT)


def write_zone_config(root: Path, cfg: dict | None = None) -> Path:
    """`root`'s `config/zones.json`, composed whole."""
    (root / "config").mkdir(parents=True, exist_ok=True)
    p = root / "config" / "zones.json"
    p.write_text(json.dumps(chukchi_zone_config() if cfg is None else cfg),
                 encoding="utf-8")
    return p


def jesup_rules():
    """The Jesup workspace's rules, no text's laid over them, as `keying.Rules`: for a
    test of a pure function that is handed rules rather than a root."""
    from harness import keying
    return keying.workspace_rules(
        Path(__file__).resolve().parents[2] / "jesup" / "bogoras-chukchee")


#: Whole-corpus `lookup.index` builds over `PROJECT` this session. The guard in
#: `test_lookup.py` reads the difference across a call, never the absolute count.
CORPUS_INDEX = {"builds": 0}


@pytest.fixture(scope="session", autouse=True)
def _memoised_corpus_index():
    """Build the real corpus's index once a session: a build walks every keyed page.

    Only a call over `PROJECT` is memoised. `tick` is a progress callback and does not
    count against it (`test_lookup.py` checks that every caller reaches the memo). An
    explicit `exclude`, even `None` or `[]`, is built fresh: `TestLeaveOneOut` compares
    `exclude=None` with a bare call, and a shared memo would make them one witness.
    """
    import harness.lookup as L
    real = L.index
    memo: dict = {}

    def build(root, *a, **k):
        # Counted at the real call, so one that bypasses the memo is counted too.
        if Path(root).resolve() == PROJECT:
            CORPUS_INDEX["builds"] += 1
        return real(root, *a, **k)

    def index_(root=Path("."), *a, **k):
        # `over` changes nothing there, where every page is confirmed.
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


#: The rulings of the fixture texts that have no database, by where one would be
#: (`test_generate.ruled`): a database each would take a second to make.
RULED: dict = {}


def patterns_of(book: str):
    """How one of the real books prints a reference, off the live rulings."""
    from harness.rulings import reference_patterns
    return reference_patterns(WORKSPACE / book)


def prints_like(root: Path, book: str) -> None:
    """Have the fixture text at `root` print its references as one of the real books does."""
    from harness import rulings_db
    from harness.layout import stem
    d, table = rulings_db.home(root), "reference_pattern"
    was = RULED.get(d)
    RULED[d] = rulings_db.Copy(b"", {**(was.rows if was else {}), (table, stem(root)):
                                     rulings_db.stored(WORKSPACE / book, table)}, [])


def _fixture_rulings(d: Path):
    """What `RULED` holds for the text whose database would be at `d`, and *The Chukchee*'s
    way of printing a reference unless the test gave another: the fixtures' words are its."""
    from harness import rulings_db
    from harness.layout import PROJECT_JSON, stem
    got = RULED.get(d) or rulings_db.Copy(b"", {}, [])
    if not (d.parent / PROJECT_JSON).is_file():
        return got
    at = ("reference_pattern", stem(d.parent))
    return rulings_db.Copy(b"", {at: rulings_db.stored(PROJECT, at[0]), **got.rows},
                           got.rounds)


@pytest.fixture(autouse=True)
def _rulings_without_a_database(request, monkeypatch):
    """A fixture text with no database has the rulings its test gave it (`_fixture_rulings`);
    outside the tests a text with no database is refused. `no_rulings_stand_in` leaves that so."""
    if "no_rulings_stand_in" not in request.keywords:
        from harness import rulings_db
        monkeypatch.setattr(rulings_db, "_absent", _fixture_rulings)
    yield
    RULED.clear()


@pytest.fixture(autouse=True)
def _a_text_at_tmp_path(request):
    """Every `tmp_path` root is a text's stores, as the harness requires of a root."""
    if "tmp_path" in request.fixturenames:
        write_project(request.getfixturevalue("tmp_path"))


def write_scan(tmp_path: Path, ref: str, size: tuple[int, int] = A4_300,
               mode: str = "L",
               ink: tuple[tuple[int, int, int, int], ...] = ()) -> Path:
    """`<tmp_path>/scans/<stem>-<ref>.png`, the layout every reader assumes."""
    from harness.layout import stem
    return write_png(tmp_path / "scans" / f"{stem(tmp_path)}-{ref}.png", size, mode, ink)


def add_lines(root: Path, ref: str, boxes: list[dict], by: str = "ed") -> None:
    """The lines added to a page, as `lines add` keeps them, whatever stands under them."""
    from harness import fixes
    fixes.write(ref, [{"op": "add", "box": [b["x0"], b["y0"], b["x1"], b["y1"]],
                       "id": b.get("id") or f"corr_{ref}-{b['y0']}", "by": by}
                      for b in boxes], root, by)


def write_zones(root: Path, ref: str, bands: list[tuple[str, int, int]],
                x0: int = 100, x1: int = 1800) -> Path:
    """A keyed page in `gt/zones/`: one labelled block per `(label, y0, y1)` band.

    A line's `zone` is derived by containment against this store, so a fixture that
    wants a running title or a footnote writes the bands here, beside its ALTO.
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

    The caption goes on the FigDesc block that carries its geometry. A newline in the
    text is a printed line break and is kept as one.
    """
    from harness.figures import save_caption_text

    by_ref: dict[str, dict[str, list[str]]] = {}
    for key, text in blocks.items():
        ref, _, suffix = key.partition("|")
        by_ref.setdefault(ref, {})[suffix] = text.split("\n")
    for ref, texts in by_ref.items():
        save_caption_text(ref, root, texts)
