"""Moving every stored coordinate into the extracted master's space.

The migration is a translation: extents do not move and the round trip is exact. Two
hazards: a text digest checks nothing on a store with no text, and part 2's pages are
2550x3525 before and after, so only the receipt says they were reached.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from lxml import etree

from harness import migrate

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"

MASTER = (2781, 3866)
RENDER = (2824, 3897)
SHIFT = [21, 15]


def _manifest(root: Path, refs: dict[str, tuple]) -> None:
    """`{ref: (master, render, offset)}`."""
    p = root / "data" / "pdf_images.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = {ref: {"master": {"w": m[0], "h": m[1], "bpc": 1, "cs": "DeviceGray",
                            "xref": 1, "rendered": False},
                 "render": list(r), "offset": list(o), "images": []}
           for ref, (m, r, o) in refs.items()}
    p.write_text(json.dumps(doc), encoding="utf-8")


def _alto(root: Path, store: str, ref: str, blocks, size=RENDER,
          with_text: bool = False, with_description: bool = True) -> Path:
    p = root / store / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = ""
    for bid, x, y, w, h in blocks:
        inner = ""
        if with_text:
            inner = (f'<TextLine ID="{bid}_l" HPOS="{x}" VPOS="{y}" '
                     f'WIDTH="{w}" HEIGHT="20" BASELINE="{x} {y + 18} '
                     f'{x + w} {y + 18}">'
                     f'<String ID="{bid}_s" CONTENT="word" HPOS="{x}" '
                     f'VPOS="{y}" WIDTH="40" HEIGHT="20"/></TextLine>')
        body += (f'<TextBlock ID="{bid}" TAGREFS="BT1" HPOS="{x}" VPOS="{y}" '
                 f'WIDTH="{w}" HEIGHT="{h}">'
                 f'<Shape><Polygon POINTS="{x} {y} {x + w} {y} '
                 f'{x + w} {y + h} {x} {y + h}"/></Shape>{inner}</TextBlock>')
    desc = "<Description><sourceImageInformation><fileName>x.png</fileName>" \
           "</sourceImageInformation></Description>" if with_description else ""
    p.write_text(
        f'<alto xmlns="{ALTO_NS}">{desc}<Layout>'
        f'<Page WIDTH="{size[0]}" HEIGHT="{size[1]}" ID="p">'
        f'<PrintSpace HPOS="0" VPOS="0" WIDTH="{size[0]}" HEIGHT="{size[1]}">'
        f"{body}</PrintSpace></Page></Layout>"
        '<Tags><OtherTag ID="BT1" LABEL="MainZone-P"/></Tags></alto>',
        encoding="utf-8")
    return p


def _boxes(path: Path):
    t = etree.parse(str(path))
    return [(b.get("ID"), int(float(b.get("HPOS"))), int(float(b.get("VPOS"))),
             int(float(b.get("WIDTH"))), int(float(b.get("HEIGHT"))))
            for b in t.iter("{*}TextBlock")]


# --- the translation ---------------------------------------------------------

def test_positions_move_and_extents_do_not(tmp_path):
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/zones", "1-100", [("mz_1-100_001", 500, 900, 1778, 160)])
    migrate.run(tmp_path, commit=True)
    assert _boxes(p) == [("mz_1-100_001", 479, 885, 1778, 160)]


def test_the_page_box_becomes_the_master(tmp_path):
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/zones", "1-100", [("a", 500, 900, 100, 100)])
    migrate.run(tmp_path, commit=True)
    t = etree.parse(str(p))
    page = t.find(".//{*}Page")
    assert (int(page.get("WIDTH")), int(page.get("HEIGHT"))) == MASTER
    ps = t.find(".//{*}PrintSpace")
    assert (int(ps.get("WIDTH")), int(ps.get("HEIGHT"))) == MASTER


def test_polygons_and_baselines_move_too(tmp_path):
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/ocr", "1-100", [("a", 500, 900, 200, 100)],
              with_text=True)
    migrate.run(tmp_path, commit=True)
    t = etree.parse(str(p))
    poly = t.find(".//{*}Polygon").get("POINTS").split()
    assert poly[:2] == ["479", "885"]
    base = t.find(".//{*}TextLine").get("BASELINE").split()
    assert base[:2] == ["479", "903"]


def test_the_translation_is_exactly_invertible(tmp_path):
    """A ratio is not, so a mistake can be undone."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    blocks = [("a", 500, 900, 1778, 160), ("b", 37, 21, 300, 90)]
    p = _alto(tmp_path, "gt/zones", "1-100", blocks)
    before = _boxes(p)
    migrate.run(tmp_path, commit=True)
    # And back, by declaring the master to be the render and vice versa.
    _manifest(tmp_path, {"1-100": (RENDER, MASTER, [-SHIFT[0], -SHIFT[1]])})
    migrate.run(tmp_path, commit=True)
    assert _boxes(p) == before


def test_a_page_already_in_master_space_is_left_alone(tmp_path):
    """All of part 2."""
    _manifest(tmp_path, {"2-100": ((2550, 3525), (2550, 3525), [0, 0])})
    p = _alto(tmp_path, "gt/zones", "2-100", [("a", 390, 600, 1776, 200)],
              size=(2550, 3525))
    rep = migrate.run(tmp_path, commit=True)
    assert rep["already"] == 1 and rep["migrated"] == 0
    assert _boxes(p) == [("a", 390, 600, 1776, 200)]


def test_a_page_in_neither_space_aborts_rather_than_guessing(tmp_path):
    """Taking an unrecognised box for the old one would shift a store twice."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    _alto(tmp_path, "gt/zones", "1-100", [("a", 10, 10, 50, 50)], size=(999, 999))
    rep = migrate.run(tmp_path, commit=True)
    assert rep["aborted"] == 1
    assert "neither" in rep["files"][0]["why"]


# --- the gates ---------------------------------------------------------------

def test_the_text_digest_is_vacuous_on_a_geometry_store(tmp_path):
    """`gt/zones/` carries no `String`, so its text digest hashes nothing; hence the
    structural one."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/zones", "1-100", [("a", 500, 900, 100, 100)])
    t = etree.parse(str(p))
    assert migrate.text_digest(t) == migrate.text_digest(etree.parse(str(
        _alto(tmp_path, "gt/zones", "1-101", [("z", 1, 2, 3, 4)]))))


def test_the_structural_digest_catches_a_changed_extent(tmp_path):
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/zones", "1-100", [("a", 500, 900, 100, 100)])
    before = migrate.structural_digest(etree.parse(str(p)))
    _alto(tmp_path, "gt/zones", "1-100", [("a", 500, 900, 101, 100)])
    assert migrate.structural_digest(etree.parse(str(p))) != before


def test_the_structural_digest_catches_a_dropped_block(tmp_path):
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/zones", "1-100",
              [("a", 500, 900, 100, 100), ("b", 500, 1100, 100, 100)])
    before = migrate.structural_digest(etree.parse(str(p)))
    _alto(tmp_path, "gt/zones", "1-100", [("a", 500, 900, 100, 100)])
    assert migrate.structural_digest(etree.parse(str(p))) != before


def test_the_structural_digest_is_blind_to_the_page_box(tmp_path):
    """`Page` and `PrintSpace` state the raster's size, so they are meant to change."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    a = _alto(tmp_path, "gt/zones", "1-100", [("a", 5, 9, 100, 100)], size=RENDER)
    b = _alto(tmp_path, "gt/zones", "1-101", [("a", 5, 9, 100, 100)], size=MASTER)
    assert (migrate.structural_digest(etree.parse(str(a)))
            == migrate.structural_digest(etree.parse(str(b))))


def test_a_clamped_human_box_is_counted_apart_from_a_machine_one(tmp_path):
    """A clamped prediction is noise; a clamped human box is a keyed judgement altered."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT), "1-101": (MASTER, RENDER, SHIFT)})
    _alto(tmp_path, "mz/zones", "1-100", [("a", 3, 4, 100, 100)])
    rep = migrate.run(tmp_path, commit=True)
    assert rep["clamped"] > 0 and rep["clamped_gt"] == 0
    _alto(tmp_path, "gt/zones", "1-101", [("a", 3, 4, 100, 100)])
    rep = migrate.run(tmp_path, commit=True)
    assert rep["clamped_gt"] > 0


# --- the stores that do not look like the others ------------------------------

def test_a_fragment_with_no_description_still_migrates(tmp_path):
    """`gt/lines/` fragments carry no `Description`, so the raster cannot be resolved
    through `sourceImageInformation/fileName`."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/lines", "1-100", [("corr_1-100-671", 500, 671, 100, 40)],
              with_description=False)
    rep = migrate.run(tmp_path, commit=True)
    assert rep["migrated"] == 1
    assert _boxes(p)[0][1:3] == (479, 656)


def test_a_correction_id_keeps_the_y_it_was_minted_at(tmp_path):
    """The id is a key, not a measurement: `corrections.save_lines` carries text
    forward by it."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/lines", "1-100", [("corr_1-100-671", 500, 671, 100, 40)],
              with_description=False)
    rep = migrate.run(tmp_path, commit=True)
    assert _boxes(p)[0][0] == "corr_1-100-671"
    assert rep["correction_pages_with_y_in_ids"] == ["1-100"]


def test_a_band_ledger_moves_in_y_and_its_prose_is_left_alone(tmp_path):
    _manifest(tmp_path, {"1-116": (MASTER, RENDER, SHIFT)})
    p = tmp_path / "gt" / "zones" / "_para_exempt.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    note = "indent 170 px against the book's 107-110, on a 695 px ink run"
    p.write_text(json.dumps({"1-116": [{"y0": 2880, "y1": 2930, "note": note}]}),
                 encoding="utf-8")
    rep = migrate.run(tmp_path, commit=True)
    got = json.loads(p.read_text(encoding="utf-8"))["1-116"][0]
    assert (got["y0"], got["y1"]) == (2865, 2915)
    assert got["note"] == note
    assert any(note[:20] in n for b in rep["bands"] for n in b["notes_with_px"])


def _bands(root: Path, y0: int = 2880) -> Path:
    p = root / "gt" / "zones" / "_para_exempt.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"1-116": [{"y0": y0, "y1": y0 + 50, "note": "n"}]}),
                 encoding="utf-8")
    return p


def _y0(p: Path) -> int:
    return json.loads(p.read_text(encoding="utf-8"))["1-116"][0]["y0"]


def test_the_same_move_run_again_leaves_a_band_ledger_alone(tmp_path):
    """A swap stopped after the stores moved and before its manifest was written is
    run again whole. A band has no page box to say it has already moved."""
    _manifest(tmp_path, {"1-116": (MASTER, RENDER, SHIFT)})
    p = _bands(tmp_path)
    for _ in range(3):
        rep = migrate.run(tmp_path, commit=True)
    assert _y0(p) == 2865
    assert {b["action"] for b in rep["bands"]} == {"already"}


def test_a_ruling_edited_since_the_move_is_not_moved_again(tmp_path):
    _manifest(tmp_path, {"1-116": (MASTER, RENDER, SHIFT)})
    p = _bands(tmp_path)
    migrate.run(tmp_path, commit=True)
    _bands(tmp_path, y0=1000)
    migrate.run(tmp_path, commit=True)
    assert _y0(p) == 1000


def test_a_move_to_another_placement_still_moves_a_band_ledger(tmp_path):
    _manifest(tmp_path, {"1-116": (MASTER, RENDER, SHIFT)})
    p = _bands(tmp_path)
    migrate.run(tmp_path, commit=True)
    _manifest(tmp_path, {"1-116": (MASTER, RENDER, [21, 20])})
    migrate.run(tmp_path, commit=True)
    assert _y0(p) == 2845


def test_a_move_stopped_before_the_ledger_was_written_is_finished(tmp_path, monkeypatch):
    _manifest(tmp_path, {"1-116": (MASTER, RENDER, SHIFT)})
    p = _bands(tmp_path)
    real = Path.replace

    def stop(self, target):
        if Path(target).name == p.name:
            raise OSError("disk full")
        return real(self, target)

    with monkeypatch.context() as m:
        m.setattr(Path, "replace", stop)
        with pytest.raises(OSError):
            migrate.run(tmp_path, commit=True)
    assert _y0(p) == 2880
    migrate.run(tmp_path, commit=True)
    assert _y0(p) == 2865


def test_the_ink_cache_is_deleted_not_migrated(tmp_path):
    """Its stamp is ALTO and exemption mtimes, never the raster, so on part 2, whose
    ALTOs do not move, every stale verdict would look valid."""
    _manifest(tmp_path, {"2-100": ((2550, 3525), (2550, 3525), [0, 0])})
    p = tmp_path / "gt" / "zones" / "_ink_cache.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('{"2-100": {"state": "clean", "stamp": [1, 2]}}', encoding="utf-8")
    rep = migrate.run(tmp_path, commit=True)
    assert "gt/zones/_ink_cache.json" in rep["dropped"]
    assert not p.exists()


# --- the receipt -------------------------------------------------------------

def test_an_unmoved_page_is_recorded_rather_than_omitted(tmp_path):
    _manifest(tmp_path, {"2-100": ((2550, 3525), (2550, 3525), [0, 0]),
                         "1-100": (MASTER, RENDER, SHIFT)})
    _alto(tmp_path, "gt/zones", "2-100", [("a", 390, 600, 100, 100)],
          size=(2550, 3525))
    _alto(tmp_path, "gt/zones", "1-100", [("b", 500, 900, 100, 100)])
    migrate.run(tmp_path, commit=True)
    doc = migrate.read_receipt(tmp_path)
    assert doc["2-100"]["shift"] == [0, 0]
    assert doc["1-100"]["shift"] == SHIFT


def _masterless(root: Path, ref: str, native, render) -> None:
    p = root / "data" / "pdf_images.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    doc[ref] = {"master": {"w": native[0], "h": native[1], "bpc": 8,
                           "cs": "DeviceRGB", "xref": 1, "rendered": True},
                "render": list(render), "offset": [0, 0], "images": []}
    p.write_text(json.dumps(doc), encoding="utf-8")


def test_a_masterless_page_gets_its_page_box_and_nothing_else(tmp_path):
    """The three RGB leaves are one 150 ppi photograph each, so their two spaces differ
    by a scale. That is safe only because they hold no coordinate."""
    _masterless(tmp_path, "1-361", (1833, 1994), (3665, 3988))
    p = _alto(tmp_path, "gt/zones", "1-361", [], size=(3665, 3988))
    rep = migrate.run(tmp_path, commit=True)
    assert rep["migrated"] == 1 and rep["aborted"] == 0
    page = etree.parse(str(p)).find(".//{*}Page")
    assert (int(page.get("WIDTH")), int(page.get("HEIGHT"))) == (1833, 1994)


def test_a_masterless_page_holding_coordinates_is_refused(tmp_path):
    """This module only translates, and that page would need a ratio."""
    _masterless(tmp_path, "1-361", (1833, 1994), (3665, 3988))
    _alto(tmp_path, "gt/zones", "1-361", [("a", 500, 900, 100, 100)],
          size=(3665, 3988))
    rep = migrate.run(tmp_path, commit=True)
    assert rep["aborted"] == 1
    assert "only translates" in rep["files"][0]["why"]


def test_a_page_box_is_not_a_coordinate(tmp_path):
    """`PrintSpace/@HPOS` states where the raster starts, always 0, so a masterless page
    with only that carries no coordinates."""
    _masterless(tmp_path, "1-001", (1391, 1933), (2781, 3866))
    _alto(tmp_path, "gt/zones", "1-001", [], size=(2781, 3866))
    assert migrate.run(tmp_path, commit=True)["aborted"] == 0


def test_report_mode_writes_nothing_at_all(tmp_path):
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    p = _alto(tmp_path, "gt/zones", "1-100", [("a", 500, 900, 100, 100)])
    cache = tmp_path / "gt" / "zones" / "_ink_cache.json"
    cache.write_text("{}", encoding="utf-8")
    rep = migrate.run(tmp_path)
    assert rep["migrated"] == 1
    assert _boxes(p) == [("a", 500, 900, 100, 100)]
    assert cache.exists()
    assert not migrate.receipt_path(tmp_path).exists()


def test_an_abort_anywhere_stops_the_receipt(tmp_path):
    """The receipt is what says the migration happened."""
    _manifest(tmp_path, {"1-100": (MASTER, RENDER, SHIFT)})
    _alto(tmp_path, "gt/zones", "1-100", [("a", 500, 900, 100, 100)])
    _alto(tmp_path, "gt/ocr", "1-101", [("b", 500, 900, 100, 100)])
    rep = migrate.run(tmp_path, commit=True)
    assert rep["aborted"] == 1
    assert rep["receipt"] == ""
    assert not migrate.receipt_path(tmp_path).exists()


def test_no_manifest_is_an_error_and_not_a_silent_no_op(tmp_path):
    rep = migrate.run(tmp_path, commit=True)
    assert "scans extract" in rep["error"]
