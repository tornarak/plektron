"""The rasters: cutting them, reading them back, and swapping a re-cut tree in.

The fixtures are real PDFs built with pymupdf, because what is under test is the
arithmetic between a PDF's coordinate space and a raster's. Assert on placement and
pixels, never on `bpc`: PyMuPDF re-encodes an inserted image as it likes.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from harness import scans
from harness.cli import main

pytest.importorskip("pymupdf")

PT = 72.0 / 300.0            # PostScript points per device pixel at 300 dpi


def _pdf(path: Path, pages: list[dict]) -> Path:
    """Write a PDF whose pages hold images at exact 300 dpi placements.

    Each page is `{"box": (w, h), "images": [(kind, (w, h, x, y, scale)), ...]}` in
    device pixels, the manifest's units, converted to points here. A `scale` that is a
    pair stretches the image, across and down.
    """
    import pymupdf
    from PIL import Image

    doc = pymupdf.open()
    for spec in pages:
        bw, bh = spec["box"]
        page = doc.new_page(width=bw * PT, height=bh * PT)
        for kind, (w, h, x, y, scale) in spec["images"]:
            im = Image.new("L", (w, h), 255)
            # A block of ink at (0, 0), so a paste's placement can be checked.
            for px in range(min(8, w)):
                for py in range(min(8, h)):
                    im.putpixel((px, py), 0)
            if kind == "bitonal":
                im = im.convert("1")
            buf = path.parent / f"_{kind}_{w}x{h}.png"
            im.save(buf)
            across, down = scale if isinstance(scale, tuple) else (scale, scale)
            rect = pymupdf.Rect(x * PT, y * PT,
                                (x + w * across) * PT, (y + h * down) * PT)
            page.insert_image(rect, filename=str(buf), keep_proportion=False)
    doc.save(str(path))
    doc.close()
    return path


def _corpus(root: Path, pages: list[dict], name: str = " Part II ") -> Path:
    d = root / "pdfs"
    d.mkdir(parents=True, exist_ok=True)
    return _pdf(d / f"The Chukchee,{name}- Test.pdf", pages)


def _one_page(root: Path, master=(400, 600), box=(400, 600), at=(0, 0), photos=()):
    images = [("bitonal", (master[0], master[1], at[0], at[1], 1.0))]
    images += [("grey", p) for p in photos]
    return _corpus(root, [{"box": box, "images": images}])


# --- the arithmetic -----------------------------------------------------------

def test_the_snap_rounds_a_float32_edge_to_the_integer_it_is():
    """`1-037`: PyMuPDF parses PDF numbers at float32, so an edge at exactly 435 arrives
    as 434.9999897. A tolerance of `1e-6` would not catch it."""
    assert scans._out(434.9999897, up=False) == 435
    assert scans._out(434.9999897, up=True) == 435
    # A real fraction rounds outward: 0.01 pt is 0.0417 px, forty times the snap.
    assert scans._out(434.5, up=False) == 434
    assert scans._out(434.5, up=True) == 435


def test_the_master_is_found_at_its_own_placement_not_the_page_box(tmp_path):
    """400x600 inside a 440x640 box at (21, 15), part 1's shape in miniature: read off
    the box, both size and origin would be wrong."""
    _one_page(tmp_path, master=(400, 600), box=(440, 640), at=(21, 15))
    manifest, records = scans.extract(tmp_path)
    assert [r["refuse"] for r in records] == [""]
    e = manifest["2-001"]
    assert (e["master"]["w"], e["master"]["h"]) == (400, 600)
    assert e["offset"] == [21, 15]
    # The box as recorded: master + offset would miss the right-hand margin.
    assert e["render"] == [440, 640]


def test_a_bitonal_page_is_cut_at_mode_1_and_its_own_size(tmp_path):
    _one_page(tmp_path, master=(400, 600), box=(440, 640), at=(21, 15))
    out = tmp_path / "cut"
    scans.extract(tmp_path, rasters=out)
    from PIL import Image
    with Image.open(out / "chukchi-2-001.png") as im:
        assert im.size == (400, 600)
        assert im.mode == "1"


def test_a_photograph_pastes_nearest_at_its_integral_scale(tmp_path):
    """Every native sample survives as an exact block, so a crop from the composite holds
    the embedded original's own pixels."""
    _one_page(tmp_path, master=(400, 600), box=(400, 600), at=(0, 0),
              photos=[(50, 40, 100, 200, 2.0)])
    manifest, _ = scans.extract(tmp_path, rasters=tmp_path / "cut")
    im0 = manifest["2-001"]["images"][0]
    assert im0["rect"] == [100, 200, 200, 280]
    assert (im0["w"], im0["h"]) == (50, 40)

    from PIL import Image
    with Image.open(tmp_path / "cut" / "chukchi-2-001.png") as im:
        assert im.mode == "L"          # a halftone is not two-valued
        # The source's 8x8 ink corner is an exact 16x16 block at the rect's origin.
        assert im.getpixel((100, 200)) == 0
        assert im.getpixel((115, 215)) == 0
        assert im.getpixel((117, 217)) != 0


def test_a_photograph_coarser_than_its_page_repeats_its_pixels_and_blends_none(tmp_path):
    """A 400 ppi photograph on a 600 dpi page, as in twelve Jesup volumes: each sample is
    shown once or twice, and no value the photograph does not hold appears."""
    _one_page(tmp_path, master=(400, 600), box=(400, 600), at=(0, 0),
              photos=[(50, 40, 100, 200, 1.5)])
    manifest, records = scans.extract(tmp_path, rasters=tmp_path / "cut")
    assert records[0]["refuse"] == ""
    assert manifest["2-001"]["images"][0]["rect"] == [100, 200, 175, 260]

    from PIL import Image
    with Image.open(tmp_path / "cut" / "chukchi-2-001.png") as im:
        photo = im.crop((100, 200, 175, 260))
    assert {v for _, v in photo.getcolors()} == {0, 255}
    # The source's 8x8 ink corner, one and a half times over.
    assert photo.point(lambda v: 255 - v).getbbox() == (0, 0, 12, 12)


# --- the refusals -------------------------------------------------------------

def test_a_master_not_at_scale_one_is_refused_not_resampled(tmp_path):
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("bitonal", (800, 1200, 0, 0, 0.5))]}])
    _, records = scans.extract(tmp_path)
    assert "not at scale 1.0" in records[0]["refuse"]


def test_two_full_page_images_are_refused(tmp_path):
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("bitonal", (400, 600, 0, 0, 1.0)),
                                   ("grey", (400, 600, 0, 0, 1.0))]}])
    _, records = scans.extract(tmp_path)
    assert "full-page images" in records[0]["refuse"]


def test_a_photo_outside_its_master_is_refused(tmp_path):
    _one_page(tmp_path, master=(400, 600), box=(500, 700), at=(0, 0),
              photos=[(50, 40, 450, 100, 1.0)])
    _, records = scans.extract(tmp_path)
    assert "falls outside the master" in records[0]["refuse"]


def test_a_photograph_finer_than_its_page_is_refused(tmp_path):
    """Pasting it would drop samples."""
    _one_page(tmp_path, master=(400, 600), box=(400, 600), at=(0, 0),
              photos=[(100, 80, 100, 200, 0.75)])
    _, records = scans.extract(tmp_path)
    assert "finer than the page" in records[0]["refuse"]


def test_a_photograph_stretched_one_way_is_refused(tmp_path):
    _one_page(tmp_path, master=(400, 600), box=(400, 600), at=(0, 0),
              photos=[(50, 40, 100, 200, (1.5, 2.0))])
    _, records = scans.extract(tmp_path)
    assert "stretched" in records[0]["refuse"]


def test_a_thin_photograph_a_pixel_off_its_scale_is_no_stretch(tmp_path):
    """`1-202`'s second photograph, 57 samples wide: 1.9737x across and 1.9982x down is a
    placement a pixel and a half short, and not a stretch."""
    _one_page(tmp_path, master=(400, 600), box=(400, 600), at=(0, 0),
              photos=[(57, 200, 100, 100, (1.9737, 1.9982))])
    assert scans.extract(tmp_path)[1][0]["refuse"] == ""


def test_a_masterless_page_that_has_a_master_is_refused(tmp_path):
    """A masterless page's two coordinate spaces differ by a scale, so a wrong member has
    every coordinate wrong by a factor. The scale check above covers the converse."""
    manifest = json.loads((tmp_path / "project.json").read_text(encoding="utf-8"))
    (tmp_path / "project.json").write_text(
        json.dumps({**manifest, "masterless": ["2-001"]}), encoding="utf-8")
    _one_page(tmp_path, master=(400, 600), box=(400, 600), at=(0, 0))
    _, records = scans.extract(tmp_path)
    assert "named in `masterless`" in records[0]["refuse"]


def _say(root: Path, **fields) -> None:
    """Lay `fields` over the fixture's manifest."""
    from harness.layout import _project
    p = root / "project.json"
    p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), **fields}),
                 encoding="utf-8")
    _project.cache_clear()   # read once per process, which a test is not


def test_the_master_scale_is_the_manifests_dpi_not_a_constant(tmp_path):
    """The page the 300-dpi text refuses as half-scale is a 600-dpi text's master."""
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("bitonal", (800, 1200, 0, 0, 0.5))]}])
    assert "not at scale 1.0" in scans.extract(tmp_path)[1][0]["refuse"]
    _say(tmp_path, dpi=600)
    manifest, records = scans.extract(tmp_path)
    assert records[0]["refuse"] == ""
    assert records[0]["master"]["w"] == 800 and manifest["_dpi"] == 600


def _coarse_part(root: Path, scan_dpi: int = 300, **fields) -> None:
    """Make part 2 a part scanned at `scan_dpi` in a 600-dpi text."""
    _say(root, dpi=600, parts=[{"n": 2, "pdf": " Part II ", "scan_dpi": scan_dpi}], **fields)


def test_a_part_scanned_coarser_than_its_text_has_each_pixel_repeated(tmp_path):
    """The master and its photograph both stand at the text's resolution, every sample an
    exact block, and the geometry is in the raster's own pixels."""
    from PIL import Image
    _one_page(tmp_path, master=(400, 600), box=(440, 640), at=(21, 15),
              photos=[(50, 40, 121, 215, 2.0)])
    _coarse_part(tmp_path)
    manifest, records = scans.extract(tmp_path, rasters=tmp_path / "cut")
    assert records[0]["refuse"] == ""
    e = manifest["2-001"]
    assert (e["master"]["w"], e["master"]["h"], e["master"]["repeat"]) == (800, 1200, 2)
    assert e["offset"] == [42, 30]
    assert e["images"][0]["rect"] == [200, 400, 400, 560]
    assert (e["images"][0]["w"], e["images"][0]["h"]) == (50, 40)
    with Image.open(tmp_path / "cut" / "chukchi-2-001.png") as im:
        assert im.size == (800, 1200)
        # The master's 8x8 ink corner is 16x16, and the photograph's is 32x32.
        assert im.getpixel((15, 15)) == 0 and im.getpixel((16, 16)) != 0
        assert im.getpixel((231, 431)) == 0 and im.getpixel((233, 433)) != 0


def test_a_repeated_bitonal_page_is_the_master_and_nothing_else(tmp_path):
    """Every pixel a 300-dpi text would have cut, twice across and twice down."""
    import numpy as np
    from PIL import Image
    _one_page(tmp_path)
    scans.extract(tmp_path, rasters=tmp_path / "once")
    _coarse_part(tmp_path)
    scans.extract(tmp_path, rasters=tmp_path / "twice")
    with Image.open(tmp_path / "once" / "chukchi-2-001.png") as a, \
            Image.open(tmp_path / "twice" / "chukchi-2-001.png") as b:
        assert (a.mode, b.mode) == ("1", "1")
        once, twice = np.asarray(a), np.asarray(b)
    assert not once.all()                  # there is ink to misplace
    assert (twice == once.repeat(2, axis=0).repeat(2, axis=1)).all()


def test_repeating_a_page_refuses_no_photograph_it_would_have_taken(tmp_path):
    """*The Koryak*'s `1-151`: a photograph a hair out of square, 0.016 of a 300-dpi pixel a
    sample. That is the scan's own, and no more of a stretch for being shown twice."""
    _one_page(tmp_path, photos=[(200, 300, 0, 0, (1.9989, 1.9828))])
    assert scans.extract(tmp_path)[1][0]["refuse"] == ""
    _coarse_part(tmp_path)
    assert scans.extract(tmp_path)[1][0]["refuse"] == ""


def test_a_part_at_the_texts_resolution_records_no_repeat(tmp_path):
    """So a manifest made before the field existed is made again byte for byte."""
    _one_page(tmp_path)
    assert "repeat" not in scans.extract(tmp_path)[0]["2-001"]["master"]


def test_a_coarse_part_is_still_held_to_the_resolution_it_names(tmp_path):
    """A 600-dpi master in a part that says 300 is refused, never doubled."""
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("bitonal", (800, 1200, 0, 0, 0.5))]}])
    _coarse_part(tmp_path)
    assert "not at scale 1.0 at 300 dpi" in scans.extract(tmp_path)[1][0]["refuse"]


def test_a_masterless_leaf_of_a_coarse_part_keeps_its_own_size(tmp_path):
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("grey", (200, 300, 0, 0, 2.0))]}])
    _coarse_part(tmp_path, masterless=["2-001"])
    manifest, records = scans.extract(tmp_path, rasters=tmp_path / "cut")
    assert records[0]["refuse"] == ""
    assert (manifest["2-001"]["master"]["w"], manifest["2-001"]["master"]["h"]) == (200, 300)


@pytest.mark.parametrize("bad", [0, 400, 1200, 300.0, "300", True])
def test_a_parts_scan_goes_a_whole_number_of_times_into_the_texts(tmp_path, bad):
    from harness.layout import ProjectError
    _one_page(tmp_path)
    _coarse_part(tmp_path, scan_dpi=bad)
    with pytest.raises(ProjectError, match="scan_dpi"):
        scans.extract(tmp_path)


def test_an_omitted_leaf_is_counted_not_refused(tmp_path):
    """A digitizer's leaf is not the book's: never read, so it cannot be refused."""
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("bitonal", (400, 600, 0, 0, 1.0)),
                                   ("grey", (400, 600, 0, 0, 1.0))]},
                       {"box": (400, 600),
                        "images": [("bitonal", (400, 600, 0, 0, 1.0))]}])
    _say(tmp_path, omit=["2-001"])
    _, records = scans.extract(tmp_path)
    assert [(r["ref"], r["refuse"]) for r in records] == [("2-002", "")]


def test_a_grey_leaf_taken_at_its_own_size_is_cut_and_audited_grey(tmp_path):
    """*The Chukchee*'s own-size leaves are RGB, but a library flyleaf is grey."""
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("grey", (200, 300, 0, 0, 2.0))]}])
    _say(tmp_path, masterless=["2-001"])
    manifest, records = scans.extract(tmp_path, rasters=tmp_path / "cut")
    assert records[0]["mode"] == "L"
    (tmp_path / "cut" / scans.TREE_MANIFEST).write_text(json.dumps(manifest),
                                                         encoding="utf-8")
    found = scans.audit(None, tmp_path, tree=tmp_path / "cut",
                        manifest=scans.read_manifest(tmp_path / "cut" / scans.TREE_MANIFEST))
    assert not [f for f in found if f["finding"] == "mode"], found


def test_a_tree_cut_at_another_dpi_is_refused_by_swap(tmp_path, capsys):
    """A shift plan cannot express a factor of two."""
    _swap_corpus(tmp_path)
    _say(tmp_path, dpi=600)
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                     str(tmp_path / "cut"))
    assert code == 1
    assert any("cut at 300 dpi" in r["why"] for r in doc["refusals"])


def test_a_dangling_pdfs_link_is_named_rather_than_traced(tmp_path):
    """Every git worktree has one: the links are relative to the primary checkout."""
    d = tmp_path / "pdfs"
    d.mkdir()
    (d / "The Chukchee, Part II - Test.pdf").symlink_to(tmp_path / "nowhere.pdf")
    with pytest.raises(FileNotFoundError, match="dangle in a worktree"):
        scans.extract(tmp_path)


# --- reading the tree back ----------------------------------------------------

def _manifest(root: Path, entries: dict) -> None:
    """`{ref: (master_wh, render_wh, offset, images)}` straight to disk."""
    doc = {}
    for ref, (m, r, o, imgs) in entries.items():
        doc[ref] = {"master": {"w": m[0], "h": m[1], "bpc": 1, "cs": "DeviceGray",
                               "xref": 1, "rendered": False},
                    "render": list(r), "offset": list(o), "images": list(imgs)}
    p = root / "data" / "pdf_images.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"_about": "test", **doc}), encoding="utf-8")


def _raster(root: Path, ref: str, size, mode="1", where="scans") -> Path:
    from PIL import Image
    p = root / where / f"chukchi-{ref}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new(mode, size, 1 if mode == "1" else 255).save(p)
    return p


def _run(capsys, *argv) -> tuple[int, dict]:
    code = main([*argv, "--json"])
    return code, json.loads(capsys.readouterr().out)


def test_info_reports_both_halves_and_whether_they_agree(tmp_path, capsys):
    _manifest(tmp_path, {"2-001": ((400, 600), (440, 640), (21, 15), [])})
    _raster(tmp_path, "2-001", (400, 600))
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "info", "2-001")
    assert code == 0
    # One table, so `--json` is a list, not an object.
    row = doc[0]
    assert row["master"] == "400x600" and row["px"] == "400x600"
    assert row["offset"] == "21,15" and row["agrees"] is True


def test_info_says_so_when_the_tree_and_the_manifest_disagree(tmp_path, capsys):
    _manifest(tmp_path, {"2-001": ((400, 600), (440, 640), (21, 15), [])})
    _raster(tmp_path, "2-001", (440, 640))         # the legacy render, still there
    _, doc = _run(capsys, "--root", str(tmp_path), "scans", "info", "2-001")
    row = doc[0]
    assert row["agrees"] is False


def test_audit_gates_on_a_size_and_on_a_mode(tmp_path, capsys):
    """A bitonal page that came back 8-bit means something resampled it."""
    _manifest(tmp_path, {"2-001": ((400, 600), (400, 600), (0, 0), []),
                         "2-002": ((400, 600), (400, 600), (0, 0), [])})
    _raster(tmp_path, "2-001", (440, 640))                  # wrong size
    _raster(tmp_path, "2-002", (400, 600), mode="L")        # wrong mode
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 1
    found = {(f["ref"], f["finding"]) for f in doc["findings"] if f["gates"]}
    assert found == {("2-001", "size"), ("2-002", "mode")}


def test_audit_is_clean_when_the_tree_is_what_the_manifest_says(tmp_path, capsys):
    _manifest(tmp_path, {"2-001": ((400, 600), (400, 600), (0, 0), [])})
    _raster(tmp_path, "2-001", (400, 600))
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 0 and doc["check"]["gating"] == 0


def test_census_counts_the_three_kinds(tmp_path, capsys):
    _manifest(tmp_path, {"2-001": ((400, 600), (400, 600), (0, 0), []),
                         "2-002": ((400, 600), (400, 600), (0, 0),
                                   [{"xref": 2, "w": 50, "h": 40, "bpc": 8,
                                     "cs": "DeviceGray", "ppi": 150,
                                     "rect": [10, 10, 110, 90]}])})
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "census", "--all")
    assert code == 0
    assert doc["census"]["bitonal"] == 1
    assert doc["census"]["composite"] == 1
    assert doc["census"]["photographs"] == 1


# --- provenance ---------------------------------------------------------------

def test_a_cut_raster_says_what_it_was_cut_from(tmp_path):
    """A file copied out of the tree leaves the manifest behind. The digest recorded is
    the PDF's: a file's hash of itself witnesses nothing."""
    pdf = _one_page(tmp_path)
    scans.extract(tmp_path, rasters=tmp_path / "cut")
    prov = scans.read_png_provenance(tmp_path / "cut" / "chukchi-2-001.png")
    assert prov.kind == "rule"             # a procedure, not a model's guess
    assert prov.model is None and prov.sha256 is None   # a rule names no checkpoint
    assert prov.inputs["ref"] == "2-001"
    # The basename, never this machine's path.
    assert prov.inputs["source"] == pdf.name
    assert prov.inputs["source_sha256"] == scans._digest(pdf)
    assert prov.inputs["master"] == "400x600"


def test_the_chunk_is_the_same_record_an_alto_would_carry(tmp_path):
    """`provenance.encode` of the same `Producer`, so `decode` reads either."""
    from harness import provenance

    _one_page(tmp_path)
    scans.extract(tmp_path, rasters=tmp_path / "cut")
    from PIL import Image
    with Image.open(tmp_path / "cut" / "chukchi-2-001.png") as im:
        raw = im.info[scans.PNG_KEY]
    assert raw.startswith(f"harness: {provenance.SCHEMA}; kind: rule; ")
    assert provenance.decode(raw) == scans.read_png_provenance(
        tmp_path / "cut" / "chukchi-2-001.png")


def test_two_runs_over_one_pdf_are_byte_identical(tmp_path):
    """No timestamp and no absolute path in the chunk, so two cuts can be compared."""
    _one_page(tmp_path)
    scans.extract(tmp_path, rasters=tmp_path / "a")
    scans.extract(tmp_path, rasters=tmp_path / "b")
    assert ((tmp_path / "a" / "chukchi-2-001.png").read_bytes()
            == (tmp_path / "b" / "chukchi-2-001.png").read_bytes())


def test_the_manifest_digests_its_sources(tmp_path):
    pdf = _one_page(tmp_path)
    manifest, _ = scans.extract(tmp_path)
    src = manifest["_sources"]["2"]
    assert src["file"] == pdf.name and src["sha256"] == scans._digest(pdf)
    assert src["pages"] == 1


def test_audit_makes_a_fuss_when_a_source_changed_underneath(tmp_path, capsys):
    """The PDFs live outside the repository behind a symlink and can be replaced, and
    every stored coordinate is keyed to pixels cut from one of them."""
    _one_page(tmp_path)
    scans.extract(tmp_path, rasters=tmp_path / "scans")
    manifest, _ = scans.extract(tmp_path)
    scans.write_manifest(manifest, tmp_path / scans.PDF_IMAGES)

    # The same corpus, re-scanned: a second page makes it a different file.
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("bitonal", (400, 600, 0, 0, 1.0))]},
                       {"box": (400, 600),
                        "images": [("bitonal", (400, 600, 0, 0, 1.0))]}])
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 1
    changed = [f for f in doc["findings"] if f["finding"] == "source-changed"]
    assert changed and changed[0]["gates"] is True


def test_a_source_this_machine_cannot_see_is_reported_and_does_not_gate(
        tmp_path, capsys):
    """A worktree's `pdfs/` links dangle, and a fresh clone's. Unverifiable is not
    wrong."""
    _one_page(tmp_path)
    manifest, _ = scans.extract(tmp_path, rasters=tmp_path / "scans")
    scans.write_manifest(manifest, tmp_path / scans.PDF_IMAGES)
    for p in (tmp_path / "pdfs").glob("*.pdf"):
        p.unlink()
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 0
    absent = [f for f in doc["findings"] if f["finding"] == "source-absent"]
    assert absent and absent[0]["gates"] is False


def test_a_raster_cut_from_another_source_is_a_gating_finding(tmp_path, capsys):
    """The chunk in the PNG and the manifest entry disagree: two different runs."""
    _one_page(tmp_path)
    manifest, _ = scans.extract(tmp_path, rasters=tmp_path / "scans")
    manifest["_sources"]["2"]["sha256"] = "0" * 64
    scans.write_manifest(manifest, tmp_path / scans.PDF_IMAGES)
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 1
    assert any(f["finding"] == "source-mismatch" for f in doc["findings"])


def test_a_raster_with_no_chunk_is_unwitnessed_not_wrong(tmp_path, capsys):
    _manifest(tmp_path, {"2-001": ((400, 600), (400, 600), (0, 0), [])})
    _raster(tmp_path, "2-001", (400, 600))
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 0
    unwit = [f for f in doc["findings"] if f["finding"] == "unwitnessed"]
    assert unwit and unwit[0]["gates"] is False


# --- the coordinate-space gate ------------------------------------------------

def _alto(root: Path, store: str, ref: str, size) -> Path:
    p = root / store / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
        f'<Page WIDTH="{size[0]}" HEIGHT="{size[1]}" ID="p">'
        f'<PrintSpace HPOS="0" VPOS="0" WIDTH="{size[0]}" HEIGHT="{size[1]}">'
        '<TextBlock ID="b" HPOS="100" VPOS="200" WIDTH="50" HEIGHT="20"/>'
        "</PrintSpace></Page></Layout></alto>", encoding="utf-8")
    return p


def test_check_gates_on_a_page_left_in_the_legacy_render(tmp_path, capsys):
    _manifest(tmp_path, {"2-001": ((400, 600), (440, 640), (21, 15), [])})
    _raster(tmp_path, "2-001", (400, 600))
    _alto(tmp_path, "gt/zones", "2-001", (440, 640))
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 1 and doc["check"]["gating"] == 1
    got, = [f for f in doc["findings"] if f["gates"]]
    assert (got["ref"], got["finding"]) == ("2-001", "space")
    assert "gt/zones" in got["detail"] and "render" in got["detail"]


def test_check_passes_when_every_page_is_in_master_space(tmp_path, capsys):
    _manifest(tmp_path, {"2-001": ((400, 600), (440, 640), (21, 15), [])})
    _raster(tmp_path, "2-001", (400, 600))
    _alto(tmp_path, "gt/zones", "2-001", (400, 600))
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "check", "--all")
    assert code == 0 and doc["check"]["boxes"] == 1


# --- the swap -----------------------------------------------------------------

def _tree(root: Path, name: str, entries: dict) -> Path:
    """A cut tree: rasters plus the manifest it was cut at."""
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    doc = {}
    for ref, (m, r, o, imgs) in entries.items():
        doc[ref] = {"master": {"w": m[0], "h": m[1], "bpc": 1, "cs": "DeviceGray",
                               "xref": 1, "rendered": False},
                    "render": list(r), "offset": list(o), "images": list(imgs)}
        _raster(root, ref, m, where=name)
    (d / scans.TREE_MANIFEST).write_text(json.dumps(doc), encoding="utf-8")
    return d


def _swap_corpus(tmp_path: Path) -> Path:
    """A corpus in the old space, and a tree cut 10 px wider and 10 px further in.

    The re-cut page must change size as well as placement: a shift at the same size is
    refused (`test_a_same_size_shift_is_refused_because_no_box_can_place_it`).
    """
    _manifest(tmp_path, {"2-001": ((400, 600), (440, 640), (21, 15), []),
                         "2-002": ((400, 600), (440, 640), (0, 0), [])})
    _raster(tmp_path, "2-001", (400, 600))
    _raster(tmp_path, "2-002", (400, 600))
    _alto(tmp_path, "gt/zones", "2-001", (400, 600))
    _alto(tmp_path, "gt/zones", "2-002", (400, 600))
    # A painted farm and a review working directory, both derived from pixels.
    _raster(tmp_path, "2-001", (400, 600), where="scans/w-figs-blotted")
    (tmp_path / "review" / "2-001" / "crops").mkdir(parents=True)
    (tmp_path / "review" / "2-001" / "proposal.json").write_text("{}", "utf-8")
    return _tree(tmp_path, "cut",
                 {"2-001": ((410, 600), (440, 640), (31, 15), []),
                  "2-002": ((400, 600), (440, 640), (0, 0), [])})


def test_swap_reports_the_shift_and_writes_nothing(tmp_path, capsys):
    _swap_corpus(tmp_path)
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                     str(tmp_path / "cut"))
    assert code == 0
    # The difference of the two offsets, 21 and 31.
    assert [(s["ref"], s["shift"]) for s in doc["shifts"]] == [("2-001", "10,0")]
    assert doc["swap"]["committed"] is False
    assert (tmp_path / "cut").is_dir()          # nothing moved
    from lxml import etree
    b = etree.parse(str(tmp_path / "gt/zones/chukchi-2-001.xml")).find(".//{*}TextBlock")
    assert b.get("HPOS") == "100"


def test_swap_names_every_dependent_and_leaves_authored_images_alone(tmp_path, capsys):
    _swap_corpus(tmp_path)
    _, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                  str(tmp_path / "cut"))
    deps = {d["dependent"] for d in doc["dependents"]}
    assert "gt/zones" in deps and "scans/w-figs-blotted" in deps
    # The select farms are links by filename, which a shift does not move.
    assert "scans/plate" not in deps
    # `review/*/` is never named whole: it holds tracked adjudications.
    assert "review/*/" not in deps
    assert "review/*/crops" in deps
    assert {t["path"] for t in doc["touched_up"]} == {"edition/page-img",
                                                      "edition/fig-img"}


def test_swap_commits_the_whole_transaction(tmp_path, capsys):
    _swap_corpus(tmp_path)
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                     str(tmp_path / "cut"), "--commit")
    assert code == 0 and doc["swap"]["committed"] is True

    from lxml import etree
    # The box moved by the shift; its extent did not.
    b = etree.parse(str(tmp_path / "gt/zones/chukchi-2-001.xml")).find(".//{*}TextBlock")
    assert (b.get("HPOS"), b.get("WIDTH")) == ("90", "50")
    b2 = etree.parse(str(tmp_path / "gt/zones/chukchi-2-002.xml")).find(".//{*}TextBlock")
    assert b2.get("HPOS") == "100"
    # The tree is installed, without the manifest it travelled with.
    assert (tmp_path / "scans" / "chukchi-2-001.png").exists()
    assert not (tmp_path / "scans" / scans.TREE_MANIFEST).exists()
    assert not (tmp_path / "cut").exists()
    # The derived images are gone; the adjudication is not.
    assert not (tmp_path / "scans/w-figs-blotted").exists()
    assert not (tmp_path / "review/2-001/crops").exists()
    assert (tmp_path / "review/2-001/proposal.json").exists()
    # The receipt covers the unmoved page too: a zero shift leaves it byte-identical,
    # and nothing else could tell which space it is in.
    receipt = json.loads((tmp_path / "data/_migrated.json").read_text())
    assert receipt["2-001"]["shift"] == [10, 0]
    assert receipt["2-002"]["shift"] == [0, 0]
    assert scans.pdf_images(tmp_path)["2-001"]["offset"] == [31, 15]


def _finer(root: Path) -> None:
    """The swap corpus, and a tree of its pages cut from a scan twice as fine."""
    _swap_corpus(root)
    old = scans.pdf_images(root)
    shutil.rmtree(root / "cut")
    _tree(root, "cut", {ref: (tuple(2 * v for v in (e["master"]["w"], e["master"]["h"])),
                              tuple(2 * v for v in e["render"]),
                              tuple(2 * v for v in e["offset"]), []) for ref, e in old.items()})
    m = root / "cut" / scans.TREE_MANIFEST
    m.write_text(json.dumps({"_dpi": 600, **json.loads(m.read_text())}), encoding="utf-8")
    _say(root, dpi=600)


def test_a_book_cut_again_twice_as_fine_has_every_coordinate_doubled(tmp_path, capsys):
    from lxml import etree
    _finer(tmp_path)
    w, h = scans.pdf_images(tmp_path)["2-001"]["master"]["w"], 600
    _alto(tmp_path, "llm/zones", "2-001", (w, h))
    fixes, seen = tmp_path / "llm/lines/chukchi-2-001.json", tmp_path / "review/2-001/lines.json"
    fixes.parent.mkdir(parents=True)
    fixes.write_text(json.dumps({"page": [w, h], "fixes": [
        {"op": "split", "line": [10, 20, 200, 40], "at": 90, "id": "corr_2-001-20-90",
         "by": "model:m"}]}), encoding="utf-8")
    seen.write_text('{"lines": [["mz_2-001_l1", 10, 20, 200, 40], ["gone", 0, 0, 0, 0]]}')
    args = ("--root", str(tmp_path), "scans", "swap", str(tmp_path / "cut"))
    code, doc = _run(capsys, *args)
    assert code == 0 and doc["swap"]["factor"] == 2 and '"at": 90' in fixes.read_text()
    code, doc = _run(capsys, *args, "--commit")
    assert code == 0 and doc["swap"]["committed"] is True
    for store in ("gt/zones", "llm/zones"):
        tree = etree.parse(str(tmp_path / store / "chukchi-2-001.xml"))
        b = tree.find(".//{*}TextBlock")
        assert (b.get("HPOS"), b.get("WIDTH")) == ("200", "100")
        assert tree.find(".//{*}Page").get("WIDTH") == str(2 * w)
    got = json.loads(fixes.read_text())
    assert got["page"] == [2 * w, 2 * h]
    assert got["fixes"][0] == {"op": "split", "line": [20, 40, 400, 80], "at": 180,
                               "id": "corr_2-001-20-90", "by": "model:m"}
    assert json.loads(seen.read_text())["lines"] == [["mz_2-001_l1", 20, 40, 400, 80],
                                                     ["gone", 0, 0, 0, 0]]
    assert scans.manifest_meta(tmp_path / scans.PDF_IMAGES)["_dpi"] == 600


def test_a_resolution_the_old_does_not_go_into_is_refused(tmp_path, capsys):
    _finer(tmp_path)
    m = tmp_path / "cut" / scans.TREE_MANIFEST
    m.write_text(json.dumps(json.loads(m.read_text()) | {"_dpi": 400}), encoding="utf-8")
    _say(tmp_path, dpi=400)
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap", str(tmp_path / "cut"))
    assert code == 1 and "whole number of times" in doc["refusals"][0]["why"]


def test_a_tree_missing_a_ref_aborts_with_nothing_moved(tmp_path, capsys):
    _swap_corpus(tmp_path)
    (tmp_path / "cut" / "chukchi-2-002.png").unlink()
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                     str(tmp_path / "cut"), "--commit")
    assert code == 1
    assert any(r["why"].startswith("missing") for r in doc["refusals"])
    assert doc["swap"]["committed"] is False
    assert (tmp_path / "cut").is_dir()
    from lxml import etree
    b = etree.parse(str(tmp_path / "gt/zones/chukchi-2-001.xml")).find(".//{*}TextBlock")
    assert b.get("HPOS") == "100"
    assert not (tmp_path / "data/_migrated.json").exists()


def test_a_same_size_shift_is_refused_because_no_box_can_place_it(tmp_path, capsys):
    """A page box of one size cannot tell "already moved" from "not yet reached". One
    guess leaves every coordinate stale and the other may shift a page twice."""
    _manifest(tmp_path, {"2-001": ((400, 600), (440, 640), (21, 15), [])})
    _raster(tmp_path, "2-001", (400, 600))
    _alto(tmp_path, "gt/zones", "2-001", (400, 600))
    _tree(tmp_path, "cut", {"2-001": ((400, 600), (440, 640), (31, 15), [])})
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                     str(tmp_path / "cut"), "--commit")
    assert code == 1
    assert any("which side of it" in r["why"] for r in doc["refusals"])
    assert doc["swap"]["committed"] is False


def test_a_tree_with_no_manifest_is_refused(tmp_path, capsys):
    _swap_corpus(tmp_path)
    (tmp_path / "cut" / scans.TREE_MANIFEST).unlink()
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                     str(tmp_path / "cut"), "--commit")
    assert code == 1
    assert "no manifest" in doc["refusals"][0]["why"]


def test_a_scaled_page_carrying_coordinates_aborts_the_swap(tmp_path):
    """Two spaces related by a ratio, which a translation cannot join. The masterless RGB
    leaves are such pages: one 150 ppi photograph each, doubled in the legacy render."""
    from harness import migrate
    old = {"1-361": {"master": {"w": 1833, "h": 1994, "rendered": True},
                     "offset": [0, 0], "render": [3665, 3988], "images": []}}
    new = {"1-361": {"master": {"w": 3665, "h": 3988, "rendered": True},
                     "offset": [0, 0], "render": [3665, 3988], "images": []}}
    step = migrate.plan(old, new)["1-361"]
    assert step["scaled"] is True

    _alto(tmp_path, "gt/fig", "1-361", (1833, 1994))
    rec = migrate.migrate_file(tmp_path / "gt/fig/chukchi-1-361.xml", step, False)
    assert rec["action"] == "ABORTED" and "only translates" in rec["why"]


# --- the flags ----------------------------------------------------------------

def test_a_partial_manifest_is_a_usage_error(tmp_path, capsys):
    """A three-page tree would pass `swap`'s audit against its own three-page manifest and
    install itself as `scans/`."""
    _one_page(tmp_path)
    code = main(["--root", str(tmp_path), "scans", "extract", "2-001", "--commit"])
    assert code == 2
    assert "whole corpus" in capsys.readouterr().err


def test_refs_without_the_write_flags_report_just_those_pages(tmp_path, capsys):
    _corpus(tmp_path, [{"box": (400, 600),
                        "images": [("bitonal", (400, 600, 0, 0, 1.0))]},
                       {"box": (400, 600),
                        "images": [("bitonal", (400, 600, 0, 0, 1.0))]}])
    code, doc = _run(capsys, "--root", str(tmp_path), "scans", "extract", "2-002")
    assert code == 0 and doc["extract"]["pages"] == 1
    assert not (tmp_path / "data" / "pdf_images.json").exists()


# --- the pool -----------------------------------------------------------------

def _multipage(root: Path, n: int) -> Path:
    """A PDF of `n` pages, each a scale-1.0 master, for the pool tests."""
    return _corpus(root, [{"box": (400, 600),
                           "images": [("bitonal", (400, 600, 0, 0, 1.0))]}
                          for _ in range(n)])


def test_the_pool_and_the_serial_arm_agree(tmp_path):
    """`parallel.py`'s rule: `--jobs N` gives the output of `--jobs 1`."""
    _multipage(tmp_path, 40)
    serial, recs1 = scans.extract(tmp_path, jobs=1)
    pooled, recs8 = scans.extract(tmp_path, jobs=8)
    assert serial == pooled
    assert [r["ref"] for r in recs1] == [r["ref"] for r in recs8]
    # Page order, not completion order.
    assert [r["ref"] for r in recs1] == [f"2-{i:03d}" for i in range(1, 41)]


def test_the_cut_rasters_agree_too(tmp_path):
    """The workers write the pixels, not the parent."""
    _multipage(tmp_path, 8)
    scans.extract(tmp_path, rasters=tmp_path / "a", jobs=1)
    scans.extract(tmp_path, rasters=tmp_path / "b", jobs=4)
    for ref in (f"2-{i:03d}" for i in range(1, 9)):
        assert ((tmp_path / "a" / f"chukchi-{ref}.png").read_bytes()
                == (tmp_path / "b" / f"chukchi-{ref}.png").read_bytes())


def test_the_bar_is_told_a_ref_and_a_page_count(tmp_path):
    """Not the work-item: a chunk is a tuple of many pages, and the bar prints whatever
    it is given with `str()`."""
    _multipage(tmp_path, 40)
    seen = []
    scans.extract(tmp_path, tick=lambda item, done, total: seen.append(
        (item, done, total)), jobs=4)
    assert all(re.fullmatch(r"\d+-\d{3}", str(i)) for i, _, _ in seen), seen[:2]
    assert [t for _, _, t in seen] == [40] * len(seen)
    assert [d for _, d, _ in seen][-1] == 40


@pytest.mark.parametrize("verb", ["info", "census", "audit", "space"])
def test_the_read_sweeps_label_their_bar_with_a_ref(tmp_path, verb):
    """Their work-items are `(ref, manifest-entry)` and `(store, Path)` pairs."""
    _manifest(tmp_path, {"2-001": ((400, 600), (400, 600), (0, 0), []),
                         "2-002": ((400, 600), (400, 600), (0, 0), [])})
    _raster(tmp_path, "2-001", (400, 600))
    _raster(tmp_path, "2-002", (400, 600))
    _alto(tmp_path, "gt/zones", "2-001", (400, 600))
    seen = []
    tick = lambda item, done, total: seen.append(str(item))   # noqa: E731
    # `info` takes a ref list; the other three read `None` as every page.
    scope = ["2-001", "2-002"] if verb == "info" else None
    getattr(scans, verb)(scope, tmp_path, tick=tick)
    assert seen, f"{verb} drew no ticks"
    assert all(re.fullmatch(r"\d+-\d{3}", s) for s in seen), seen


def test_a_raster_is_opened_once_for_its_size_and_its_provenance(tmp_path, monkeypatch):
    """This has to run over NFS, where each open is a round trip."""
    from PIL import Image
    _one_page(tmp_path)
    scans.extract(tmp_path, rasters=tmp_path / "scans")
    opened, real = [], Image.open
    monkeypatch.setattr(Image, "open", lambda p, *a, **k: opened.append(p) or real(p, *a, **k))
    facts = scans._raster_facts(tmp_path / "scans" / "chukchi-2-001.png")
    assert len(opened) == 1
    assert facts["px"] == "400x600"
    assert facts["prov"] is not None and facts["prov"].kind == "rule"


def test_the_dependents_table_counts_this_run_and_not_the_graph(tmp_path, capsys):
    """A dry run says what this swap would change, not what depends on the geometry."""
    _swap_corpus(tmp_path)                       # 2-001 shifts, 2-002 does not
    _, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                  str(tmp_path / "cut"))
    by = {d["dependent"]: d for d in doc["dependents"]}
    assert (by["gt/zones"]["files"], by["gt/zones"]["changes"]) == (2, 1)
    assert by["gt/zones"]["response"] == "moved"
    # An empty store.
    assert by["gt/ocr"]["changes"] == 0 and by["gt/ocr"]["response"] == "—"
    # The painted farm holds one raster and loses it.
    assert by["scans/w-figs-blotted"]["changes"] == 1
    assert doc["swap"]["pages_shifted"] == 1
    assert doc["swap"]["files_changing"] == 1


def test_a_swap_that_would_do_nothing_says_so(tmp_path, capsys):
    """A re-cut from the same PDFs."""
    _manifest(tmp_path, {"2-001": ((400, 600), (400, 600), (0, 0), [])})
    _raster(tmp_path, "2-001", (400, 600))
    _alto(tmp_path, "gt/zones", "2-001", (400, 600))
    _tree(tmp_path, "cut", {"2-001": ((400, 600), (400, 600), (0, 0), [])})
    _, doc = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                  str(tmp_path / "cut"))
    assert doc["swap"]["pages_shifted"] == 0
    assert doc["swap"]["files_changing"] == 0
    assert all(d["response"] == "—" for d in doc["dependents"]
               if d["kind"] == "coordinates")


def test_the_swap_carries_the_trees_source_digests(tmp_path, capsys):
    """`read_manifest` strips every underscore key, `_sources` among them, and without
    `_sources` `audit` cannot say what a raster was cut from."""
    _swap_corpus(tmp_path)
    src = {"2": {"file": "test.pdf", "sha256": "a" * 64, "bytes": 1, "pages": 2}}
    tree_manifest = tmp_path / "cut" / scans.TREE_MANIFEST
    doc = json.loads(tree_manifest.read_text())
    tree_manifest.write_text(json.dumps({"_sources": src, **doc}))

    code, _ = _run(capsys, "--root", str(tmp_path), "scans", "swap",
                   str(tmp_path / "cut"), "--commit")
    assert code == 0
    after = scans.manifest_meta(tmp_path / scans.PDF_IMAGES)
    assert after["_sources"] == src, "the tree's digests did not survive the swap"
    assert "_about" in after
