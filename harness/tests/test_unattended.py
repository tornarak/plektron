"""What a run nobody is watching must not pass over in silence.

Each of these was found by breaking one input in a copy of the book (2026-12-26):
a damaged ruling file read as no rulings and the next save erased the rest, one
unreadable picture took a whole sweep's report with it, a page nothing was done to
exited 0, a page whose text had moved still read as finished, and every pixel
threshold meant half its size on a 600-dpi scan.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from conftest import write_scan, write_zones
from test_marginal_ink import _page as ink_page
from test_mz_to_gt import _mz_page, _proposal
from test_pipeline_state import touch

from harness import corrections, figures, layout, lines, recognize, textlayer
from harness import zones as zn
from harness.cli import main
from harness.pipeline import page_state

REF = "1-048"


def _dpi(root: Path, dpi: int) -> None:
    p = root / "project.json"
    p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), "dpi": dpi}),
                 encoding="utf-8")
    layout._project.cache_clear()


# ------------------------------------------------- a damaged ruling file

RULINGS = [
    ("gt/zones/_rule_exempt.json", zn.load_exempt,
     lambda r: zn.set_exempt(REF, ["rank-monotone"], r)),
    ("gt/zones/_ink_exempt.json", zn.load_ink_exempt,
     lambda r: zn.set_ink_exempt(REF, [{"y0": 1, "y1": 9, "note": "smudge"}], r)),
    ("gt/lines/_ink_exempt.json", corrections.load_ink_exempt,
     lambda r: corrections.set_ink_exempt(REF, [{"y0": 1, "y1": 9, "note": "smudge"}], r)),
    ("gt/fig/_rule_exempt.json", figures.load_rule_exempt,
     lambda r: figures.set_rule_exempt(REF, {"captions-lte-figures": "two to one"}, r)),
]


@pytest.mark.parametrize("name, load, save", RULINGS, ids=[r[0] for r in RULINGS])
@pytest.mark.parametrize("damaged", ['{"1-021": [', "[]"])
def test_a_damaged_ruling_file_is_refused_and_never_written_over(
        tmp_path, name, load, save, damaged):
    p = tmp_path / name
    p.parent.mkdir(parents=True)
    assert load(tmp_path) == {}                     # absent is no rulings, still
    p.write_text(damaged, encoding="utf-8")
    with pytest.raises(ValueError, match=p.name):
        load(tmp_path)
    with pytest.raises(ValueError, match=p.name):
        save(tmp_path)
    assert p.read_text(encoding="utf-8") == damaged


# ------------------------------------------------- one bad page in a sweep

def _sweepable(root: Path, *refs: str) -> None:
    for ref in refs:
        touch(root, f"{zn.BLOTDIR}/chukchi-{ref}.png")


def _bad(ref, *a, **k):
    if ref == "1-049":
        raise OSError("cannot identify image file")
    return {"ref": ref, "path": "", "zones": 1, "lines": 1, "chars": 1}


def test_an_unreadable_page_does_not_stop_the_zoning(tmp_path, monkeypatch, capsys):
    _sweepable(tmp_path, "1-048", "1-049", "1-051")
    monkeypatch.setattr(zn, "load_segmenter", lambda *a, **k: (object(), "sha"))
    monkeypatch.setattr(zn, "predict", _bad)
    rep = zn.predict_all(tmp_path, refs=["1-048", "1-049", "1-051"])
    assert rep["predicted"] == 2
    assert rep["failed"] == 1 and [f["ref"] for f in rep["failures"]] == ["1-049"]
    assert "cannot identify" in rep["failures"][0]["why"]
    assert main(["zones", "predict", "1-048", "1-049", "--root", str(tmp_path)]) == 1
    assert "1-049" in capsys.readouterr().out


def test_an_unreadable_page_does_not_stop_the_recognition(tmp_path, monkeypatch, capsys):
    _sweepable(tmp_path, "1-048", "1-049", "1-051")
    monkeypatch.setattr(zn, "load_segmenter", lambda *a, **k: (object(), "sha"))
    monkeypatch.setattr(recognize, "load_recognizer", lambda *a, **k: (object(), "sha"))
    monkeypatch.setattr(recognize, "recognizer_sha", lambda *a, **k: "sha")
    monkeypatch.setattr(recognize, "predict", _bad)
    rep = recognize.predict_all(tmp_path, ["1-048", "1-049", "1-051"], jobs=1)
    assert rep["predicted"] == 2 and [f["ref"] for f in rep["failures"]] == ["1-049"]
    assert main(["ocr", "predict", "1-048", "1-049", "--jobs", "1",
                 "--root", str(tmp_path)]) == 1
    assert "cannot identify" in capsys.readouterr().out


class _Pool:
    """`ProcessPoolExecutor`'s surface, in this process: a spawned worker cannot see
    a monkeypatched predictor, and what is under test is the parent's fold."""

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def submit(self, fn, *a):
        from concurrent.futures import Future
        f = Future()
        try:
            f.set_result(fn(*a))
        except Exception as e:                                   # noqa: BLE001
            f.set_exception(e)
        return f


def test_a_pooled_sweep_keeps_the_pages_that_worked(tmp_path, monkeypatch):
    import concurrent.futures as cf
    monkeypatch.setattr(cf, "ProcessPoolExecutor", _Pool)
    monkeypatch.setattr(recognize, "_worker_predict", _bad)
    done, failures, _ = recognize._predict_pool(
        ["1-048", "1-049", "1-051"], 2, tmp_path, "s", "r", "cpu")
    assert [d["ref"] for d in done] == ["1-048", "1-051"]
    assert [f["ref"] for f in failures] == ["1-049"]


def test_a_pool_that_died_is_not_a_list_of_bad_pages(tmp_path, monkeypatch):
    """No worker came up: every page would read as unreadable, and none is."""
    import concurrent.futures as cf
    from concurrent.futures.process import BrokenProcessPool

    def dead(ref):
        raise BrokenProcessPool("a worker died")
    monkeypatch.setattr(cf, "ProcessPoolExecutor", _Pool)
    monkeypatch.setattr(recognize, "_worker_predict", dead)
    with pytest.raises(BrokenProcessPool):
        recognize._predict_pool(["1-048"], 2, tmp_path, "s", "r", "cpu")


@pytest.mark.parametrize("name", ["proposal.json", "decision.json"])
def test_a_damaged_review_file_is_named(tmp_path, name):
    from harness.review import load_decisions, load_proposal
    touch(tmp_path, f"review/{REF}/{name}").write_text('{"lines": {"0', encoding="utf-8")
    with pytest.raises(ValueError, match=rf"{REF}.*{name}"):
        (load_proposal if name[0] == "p" else load_decisions)(REF, tmp_path)


def test_a_restore_sweep_goes_past_a_damaged_decision(tmp_path, capsys):
    from harness.review import save_decisions
    for ref in ("1-060", "1-061"):
        _mz_page(tmp_path, ref)
        _proposal(tmp_path, ("one", "two"), ref)
        save_decisions(ref, {0: {"text": "one"}, 1: {"text": "two"}}, tmp_path)
    (tmp_path / "review/1-060/decision.json").write_text('{"lines": {"0', encoding="utf-8")
    assert main(["ocr", "restore", "--all", "--commit", "--root", str(tmp_path)]) == 1
    assert (tmp_path / "gt/ocr/chukchi-1-061.xml").exists()
    assert "decision.json" in capsys.readouterr().out


def test_a_damaged_page_file_is_an_error_that_names_it(tmp_path, capsys):
    """Every page is built against the whole book's text, so one cut-short file stops
    the build; it did, with a parser's traceback."""
    from test_generate import lines_at, stores
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["Body."]))])
    p = tmp_path / "gt/ocr/chukchi-1-021.xml"
    p.write_bytes(p.read_bytes()[:200])
    assert main(["tei", "generate", "--all", "--root", str(tmp_path)]) == 2
    assert "chukchi-1-021.xml" in capsys.readouterr().err


# ------------------------------------------------- nothing done is not success

@pytest.mark.parametrize("argv", [
    ["tei", "generate", "1-999"], ["ocr", "predict", "1-999"],
    ["zones", "predict", "1-999"], ["ocr", "import", "1-999"]])
def test_a_page_that_could_not_be_done_is_not_a_clean_exit(tmp_path, argv, monkeypatch):
    monkeypatch.setattr(recognize, "recognizer_sha", lambda *a, **k: "sha")
    assert main([*argv, "--root", str(tmp_path)]) in (1, 2)


def test_a_sweep_reports_text_nobody_zoned(tmp_path, capsys):
    """It was left out of `--all`'s own list, so nothing said the page was missing."""
    from test_generate import alto, lines_at
    alto(tmp_path, "1-021", [("MainZone-P", lines_at(["Body."]))])
    assert main(["tei", "generate", "--all", "--root", str(tmp_path)]) == 1
    assert "1-021" in capsys.readouterr().out


# ------------------------------------------------- a built page behind its text

def _built(root: Path) -> None:
    write_scan(root, REF)
    for i, rel in enumerate(("gt/zones", "gt/ocr", "tei")):
        p = touch(root, f"{rel}/chukchi-{REF}.xml")
        os.utime(p, ns=(10**18 + i, 10**18 + i))


@pytest.mark.parametrize("store", ["gt/zones", "gt/ocr", "gt/fig"])
def test_a_page_older_than_what_it_is_built_from_is_not_finished(tmp_path, store):
    _built(tmp_path)
    assert (page_state(REF, tmp_path)["built"], page_state(REF, tmp_path)["next"]) == (
        "current", "")
    os.utime(touch(tmp_path, f"{store}/chukchi-{REF}.xml"), ns=(2 * 10**18, 2 * 10**18))
    row = page_state(REF, tmp_path)
    assert (row["built"], row["next"], row["stage"]) == ("stale", "tei generate", "ocr-gt")


def test_a_page_whose_text_is_gone_is_not_finished(tmp_path):
    _built(tmp_path)
    (tmp_path / f"gt/ocr/chukchi-{REF}.xml").unlink()
    row = page_state(REF, tmp_path)
    assert row["built"] == "orphan" and row["next"] and row["stage"] != "generated"


def test_generating_an_unchanged_page_settles_that_it_is_current(tmp_path):
    """The text file is newer and says the same: the page is not rewritten, but the
    question whether it is behind has been answered."""
    from test_generate import band, lines_at, stores

    from harness import generate as gen
    assert band
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["Body."]))])
    gen.generate("1-021", tmp_path)
    page = gen.gen_path("1-021", tmp_path)
    os.utime(page, ns=(10**18, 10**18))
    assert page_state("1-021", tmp_path)["built"] == "stale"
    assert gen.generate("1-021", tmp_path)["written"] is False
    assert page_state("1-021", tmp_path)["built"] == "current"


# ------------------------------------------------- a threshold is a physical size

def test_a_speck_at_600_dpi_is_not_a_line(tmp_path):
    root = ink_page(tmp_path, mark=(700, 900, 100, 130))
    assert len(lines.line_gaps(REF, root, "gt/ocr")) == 1
    _dpi(root, 600)
    assert lines.line_gaps(REF, root, "gt/ocr") == []


def test_words_a_line_apart_at_600_dpi_are_one_band(tmp_path):
    """90 px is wider than a word space at 300 dpi and an ordinary one at 600."""
    from PIL import Image
    root = ink_page(tmp_path, mark=(600, 700, 300, 350))
    p = root / f"scans/chukchi-{REF}.png"
    img = Image.open(p).convert("RGB")
    img.paste((0, 0, 0), (790, 300, 900, 350))
    img.save(p)
    assert len(lines.line_gaps(REF, root, "gt/ocr")) == 2
    _dpi(root, 600)
    assert len(lines.line_gaps(REF, root, "gt/ocr")) == 1


def test_a_line_crop_keeps_its_margin_at_600_dpi():
    rec = {"hpos": 1000, "vpos": 1000, "width": 500, "height": 80}
    at300 = lines.line_box(rec, 1, 1, (5000, 5000))
    at600 = lines.line_box(rec, 1, 1, (5000, 5000), dpi=600)
    assert at300 == (944, 990, 1556, 1098)
    assert at600 == (888, 980, 1612, 1116)


def test_the_text_layer_fit_is_the_same_at_half_the_resolution():
    """`textlayer`'s sizes were measured at 600 dpi, so they halve at 300."""
    from test_textlayer import _layer_rows, _page_ink
    ink_b = [800 + 125 * i for i in range(36)]
    rows = _layer_rows(ink_b, lambda b: round(-0.015 * (b - 800)))
    ink = _page_ink(ink_b)
    full, fit = textlayer.align(rows, ink, 600)
    half = [{**r, "box": tuple(v // 2 for v in r["box"]), "baseline": r["baseline"] // 2}
            for r in rows]
    got, small = textlayer.align(half, ink[::2, ::2], 300)
    assert fit["applied"] and small["applied"]
    assert all(abs(a["baseline"] / 2 - b["baseline"]) <= 2
               for a, b in zip(full, got, strict=True))


def test_zones_text_outside_every_band_scales_too(tmp_path):
    assert write_zones
    root = ink_page(tmp_path, mark=(60, 500, 400, 430))
    zones = [{"y0": 90, "y1": 150}]
    assert len(zn.uncovered_ink(REF, zones, root)) == 1
    _dpi(root, 600)
    assert zn.uncovered_ink(REF, zones, root) == []


# ------------------------------------------------- print no line holds

def _line(y: int) -> tuple[int, int, int, int]:
    return (100, y, 1800, y + 40)


def _printed(root: Path, *ink: tuple[int, int, int, int]) -> None:
    """The scan of `test_readings._page`'s three lines, with `ink` printed besides."""
    from conftest import write_zone_config
    write_zone_config(root)
    write_scan(root, "1-060", ink=tuple(
        _line(265 + 60 * i) for i in range(3)) + ink)


def _reading(root: Path) -> None:
    from test_readings import _page, _rule
    _rule(root)
    _page(root)


def test_a_reading_with_a_printed_line_missing_is_not_published(tmp_path, capsys):
    """Ten lines were taken out of a page's machine text and out of its reading, which
    agree with each other then, and every gate passed it as finished."""
    _reading(tmp_path)
    _printed(tmp_path, _line(900))
    argv = ["ocr", "publish", "--all", "--commit", "--root", str(tmp_path)]
    assert main(argv) == 1
    assert "y 900" in capsys.readouterr().out
    assert not (tmp_path / "llm/ocr/chukchi-1-060.xml").exists()
    # The editor's way out: say what the band is.
    corrections.set_ink_exempt("1-060", [{"y0": 895, "y1": 945, "note": "bleed"}], tmp_path)
    assert main(argv) == 0


def test_dirt_and_the_leafs_edge_hold_no_page(tmp_path):
    _reading(tmp_path)
    _printed(tmp_path, (300, 900, 322, 922), (100, 3860, 1800, 3890))
    assert main(["ocr", "publish", "--all", "--commit", "--root", str(tmp_path)]) == 0


def test_a_reading_with_no_scan_to_check_it_against_is_not_published(tmp_path):
    _reading(tmp_path)
    (tmp_path / "scans/chukchi-1-060.png").unlink(missing_ok=True)
    assert main(["ocr", "publish", "--all", "--root", str(tmp_path)]) == 1


def test_a_page_that_stands_on_its_reading_alone_is_checked_and_a_reviewed_one_is_not(
        tmp_path):
    from test_prose_stands import PAGE, _read, _text

    from harness.review import restore, save_decisions
    _read(_text(tmp_path), {0: PAGE[0], 1: PAGE[1]}, "1-060")
    _printed(tmp_path, _line(900))
    with pytest.raises(ValueError, match="no line holds"):
        restore("1-060", tmp_path, "mz/ocr")
    save_decisions("1-060", {i: {"text": PAGE[i]["text"]} for i in (0, 1)}, tmp_path)
    assert restore("1-060", tmp_path, "mz/ocr")["lines"] == 2


@pytest.mark.parametrize("ref, damage", [("1-009", False), ("1-001", True)],
                         ids=["past the PDF's end", "a PDF that will not open"])
def test_a_page_the_pdf_does_not_give_is_refused_not_a_traceback(
        tmp_path, capsys, ref, damage):
    from test_textlayer import _text
    pdf = _text(tmp_path, [("строка", 100, 100)])
    if damage:
        pdf.write_bytes(b"cut short")
    assert main(["ocr", "import", ref, "--root", str(tmp_path)]) == 1
    assert ref in capsys.readouterr().out
