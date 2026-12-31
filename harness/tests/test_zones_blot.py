"""The training corpus: figure-blotted rasters, and the segtrain symlink farm.

The blot is white because it is training input: a coloured box, as `lines.write_blot`
paints for a human, exists nowhere at inference time. The source mode is kept because
figure-less pages are links to the untouched scan, and colour depth must not come to
mean "has a figure".
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from harness import zones as zn
from harness.layout import stem


def make_scan(tmp_path: Path, ref: str, size=(600, 800), mode="RGB"):
    d = tmp_path / "scans"
    d.mkdir(parents=True, exist_ok=True)
    im = Image.new(mode, size, "white" if mode == "RGB" else 255)
    # A black block where the "figure" will be, so blotting is observable.
    im.paste(Image.new(mode, (200, 150), "black" if mode == "RGB" else 0), (100, 300))
    im.save(d / f"{stem(tmp_path)}-{ref}.png")


def make_fig_alto(tmp_path: Path, ref: str, size=(600, 800),
                  box=(100, 300, 200, 150)):
    d = tmp_path / "gt" / "fig"
    d.mkdir(parents=True, exist_ok=True)
    x, y, w, h = box
    (d / f"chukchi-{ref}.xml").write_text(f"""<?xml version="1.0"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Tags><OtherTag ID="BT1" LABEL="GraphicZone" DESCRIPTION="block type GraphicZone"/></Tags>
  <Layout><Page WIDTH="{size[0]}" HEIGHT="{size[1]}">
    <PrintSpace HPOS="0" VPOS="0" WIDTH="{size[0]}" HEIGHT="{size[1]}">
      <TextBlock HPOS="{x}" VPOS="{y}" WIDTH="{w}" HEIGHT="{h}" ID="b1" TAGREFS="BT1">
        <Shape><Polygon POINTS="{x} {y} {x+w} {y} {x+w} {y+h} {x} {y+h}"/></Shape>
      </TextBlock>
    </PrintSpace></Page></Layout></alto>""", encoding="utf-8")


def test_a_figure_page_is_painted_white(tmp_path):
    make_scan(tmp_path, "3-006")
    make_fig_alto(tmp_path, "3-006")
    rep = zn.blot_one("3-006", tmp_path)
    assert rep["action"] == "painted" and rep["painted"] == 1
    im = Image.open(rep["path"])
    assert im.getpixel((150, 350)) == (255, 255, 255)


def test_the_blot_keeps_the_source_mode(tmp_path):
    make_scan(tmp_path, "3-006")
    make_fig_alto(tmp_path, "3-006")
    make_scan(tmp_path, "1-048")
    painted = Image.open(zn.blot_one("3-006", tmp_path)["path"])
    linked = Image.open(zn.blot_one("1-048", tmp_path)["path"])
    assert painted.mode == linked.mode == "RGB"


def test_the_blot_keeps_the_page_dimensions(tmp_path):
    make_scan(tmp_path, "3-006")
    make_fig_alto(tmp_path, "3-006")
    assert Image.open(zn.blot_one("3-006", tmp_path)["path"]).size == (600, 800)


def test_text_outside_the_figure_survives(tmp_path):
    make_scan(tmp_path, "3-006")
    make_fig_alto(tmp_path, "3-006", box=(100, 300, 50, 50))
    im = Image.open(zn.blot_one("3-006", tmp_path)["path"])
    assert im.getpixel((125, 325)) == (255, 255, 255)   # inside the zone
    assert im.getpixel((250, 400)) == (0, 0, 0)         # the rest of the block


def test_a_figureless_page_is_linked_not_copied(tmp_path):
    make_scan(tmp_path, "1-048")
    rep = zn.blot_one("1-048", tmp_path)
    assert rep["action"] == "linked"
    assert Path(rep["path"]).is_symlink()


def test_the_link_is_relative(tmp_path):
    """So the tree survives the repo being moved."""
    make_scan(tmp_path, "1-048")
    link = Path(zn.blot_one("1-048", tmp_path)["path"])
    assert not Path(link.readlink()).is_absolute()


def test_blotting_is_idempotent_and_unconditional(tmp_path):
    """A figure ALTO corrected after the blot must not leave a stale raster."""
    make_scan(tmp_path, "3-006")
    make_fig_alto(tmp_path, "3-006", box=(100, 300, 50, 50))
    zn.blot_one("3-006", tmp_path)
    make_fig_alto(tmp_path, "3-006", box=(100, 300, 200, 150))
    zn.blot_one("3-006", tmp_path)
    im = Image.open(zn.blot_dir(tmp_path) / "chukchi-3-006.png")
    assert im.getpixel((250, 400)) == (255, 255, 255)


def test_relinking_over_an_existing_link_does_not_fail(tmp_path):
    make_scan(tmp_path, "1-048")
    zn.blot_one("1-048", tmp_path)
    assert zn.blot_one("1-048", tmp_path)["action"] == "linked"


def test_missing_raster_is_reported_not_raised(tmp_path):
    assert zn.blot_one("9-999", tmp_path)["action"] == "no-raster"


def test_sweep_counts_both_kinds(tmp_path):
    for ref in ("1-048", "1-151", "3-006"):
        make_scan(tmp_path, ref)
    make_fig_alto(tmp_path, "3-006")
    rep = zn.blot_all(tmp_path)
    assert (rep["painted"], rep["linked"], rep["total"]) == (1, 2, 3)


# ------------------------------------------------------------------ assemble

def keyed(tmp_path: Path, ref: str, split: str = "train"):
    make_scan(tmp_path, ref)
    zn.save_zones(ref, [{"label": "MainZone-P", "x0": 100, "y0": 100,
                         "x1": 500, "y1": 700}], tmp_path, split=split)


def _two_books(tmp_path):
    """The book a model is for, and one beside it with ten pages to train on and one held out."""
    from conftest import write_project
    (tmp_path / "workspace.json").write_text("{}")
    new, old = write_project(tmp_path / "new", "koryak"), write_project(tmp_path / "old")
    keyed(new, "1-010")
    keyed(new, "1-011", split="eval")
    for n in range(10):
        keyed(old, f"1-{n + 100}")
    keyed(old, "1-200", split="eval")
    zn.blot_all(new)
    zn.blot_all(old)
    return new


def test_a_share_of_another_books_pages_trains_with_this_ones(tmp_path):
    new = _two_books(tmp_path)
    rep = zn.assemble(new, also={"old": 0.5})
    listed = (Path(rep["dir"]) / "train.lst").read_text().split()
    theirs = [p for p in listed if "chukchi-" in p]
    assert 1 < len(theirs) < 10 and rep["train"] == len(theirs) + 1
    assert rep["also"] == f"old {len(theirs)}"
    assert all((new / p).with_suffix(e).exists() for p in listed for e in (".xml", ".png"))
    zn.assemble(new, also={"old": 0.5})                     # the same pages each time
    assert (Path(rep["dir"]) / "train.lst").read_text().split() == listed


def test_only_this_books_pages_are_held_out(tmp_path):
    new = _two_books(tmp_path)
    rep = zn.assemble(new, also={"old": 1.0})
    assert rep["eval"] == 1 and rep["train"] == 11
    assert "chukchi" not in (Path(rep["dir"]) / "eval.lst").read_text()
    assert "1-200" not in (Path(rep["dir"]) / "train.lst").read_text()


def test_pages_only_agents_have_zoned_train_when_asked_for(tmp_path):
    new = _two_books(tmp_path)
    for n in range(300, 330):
        keyed(new, f"1-{n}")
        kept = zn.alto_for(f"1-{n}", new)
        (new / "llm/zones").mkdir(parents=True, exist_ok=True)
        kept.rename(new / "llm/zones" / kept.name)
    lst = new / "gt/zones/_train.lst"
    lst.write_text("".join(x + "\n" for x in lst.read_text().split() if "1-3" not in x))
    zn.blot_all(new)
    assert zn.assemble(new)["train"] == 1
    rep = zn.assemble(new, unreviewed=True)
    assert rep["unreviewed"] == 30 and rep["train"] + rep["eval"] == 32
    assert 1 < rep["eval"] < 16
    held = (Path(rep["dir"]) / "eval.lst").read_text()
    assert "1-011" in held
    zn.assemble(new, unreviewed=True)
    assert (Path(rep["dir"]) / "eval.lst").read_text() == held


def test_a_book_that_is_not_there_is_refused(tmp_path):
    new = _two_books(tmp_path)
    with pytest.raises(ValueError, match="no book"):
        zn.assemble(new, also={"elsewhere": 0.5})


def test_assembly_pairs_each_alto_with_its_blotted_raster(tmp_path):
    """ketos resolves the image through the ALTO's own fileName, relative to the XML."""
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    work = Path(rep["dir"])
    assert (work / "chukchi-1-048.xml").is_symlink()
    assert (work / "chukchi-1-048.png").is_symlink()
    assert (work / "chukchi-1-048.png").resolve() == \
        (zn.blot_dir(tmp_path) / "chukchi-1-048.png").resolve()


def test_assembly_splits_by_the_marks(tmp_path):
    keyed(tmp_path, "1-048", "train")
    keyed(tmp_path, "1-151", "eval")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    assert (rep["train"], rep["eval"]) == (1, 1)
    work = Path(rep["dir"])
    assert "chukchi-1-048.xml" in (work / "train.lst").read_text()
    assert "chukchi-1-151.xml" in (work / "eval.lst").read_text()


def test_the_lists_name_the_work_dir_copy_not_the_store(tmp_path):
    """kraken reads the raster from `filename.parent / fileName`, so a path resolved
    through the symlink to `gt/zones/` would never reach the blotted one."""
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    line = (Path(rep["dir"]) / "train.lst").read_text().strip()
    assert line == f"{zn.DATADIR}/chukchi-1-048.xml"
    assert "gt/zones" not in line


def test_the_lists_hold_no_absolute_path(tmp_path):
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    for split in ("train", "eval"):
        for line in (Path(rep["dir"]) / f"{split}.lst").read_text().split():
            assert not Path(line).is_absolute()


def test_assembly_leaves_exempt_pages_out_of_both_lists(tmp_path):
    """A plate is neither an example of the layout nor a fair test of it."""
    keyed(tmp_path, "1-048", "train")
    keyed(tmp_path, "1-049", "plate")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    assert (rep["train"], rep["eval"], rep["exempt_skipped"]) == (1, 0, 1)
    work = Path(rep["dir"])
    assert not (work / "chukchi-1-049.xml").exists()
    assert "chukchi-1-049" not in (work / "train.lst").read_text()
    assert "chukchi-1-049" not in (work / "eval.lst").read_text()


def test_assembly_refuses_a_page_with_no_blot(tmp_path):
    """Falling back to the plain scan would train part of the set unblotted."""
    keyed(tmp_path, "1-048")
    rep = zn.assemble(tmp_path)
    assert rep["missing_blot"] == "1-048"
    assert rep["train"] == 0
    assert not (Path(rep["dir"]) / "chukchi-1-048.xml").exists()


def test_assembly_is_rerunnable(tmp_path):
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    zn.assemble(tmp_path)
    assert zn.assemble(tmp_path)["train"] == 1


def test_assembly_reports_a_command_it_does_not_run(tmp_path):
    """The ketos CLI moves between majors, so the note says to check the flags."""
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    assert "ketos" in rep["command"] and "segtrain" in rep["command"]
    assert "ketos --help" in rep["note"]
    assert Path(rep["dir"]).name in rep["command"]      # the lists it just wrote


def test_the_seed_precedes_the_subcommand(tmp_path):
    """kraken 7's `-s` is the seed on the `ketos` group and the VGSL spec on `segtrain`:
    put after, it would train a different network."""
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    head, tail = zn.assemble(tmp_path)["command"].split("segtrain", 1)
    assert "-s 42" in head and " -s " not in tail


def test_the_command_runs_as_printed(tmp_path):
    """The device and worker count are read off the machine: kraken's default is one
    data-loading worker, far too slow for this corpus."""
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    dev, wrk = zn._runtime_flags()
    assert f"-d {dev}" in rep["command"] and f"--workers {wrk}" in rep["command"]
    # Placeholders in the template, never one machine's values.
    for literal in ("cuda:0", "cpu", "--workers 1", "--workers 14"):
        assert literal not in zn.SEGTRAIN_CMD
    assert wrk >= 1 and dev in ("cpu", "cuda:0")


def test_the_command_fine_tunes_blla_rather_than_starting_over(tmp_path):
    """`new` replaces blla's classes with these regions. Not `both`: `--help` lists it,
    but kraken 7.0.3 implements only `fail`, `union` and `new`."""
    keyed(tmp_path, "1-048")
    zn.blot_all(tmp_path)
    cmd = zn.assemble(tmp_path)["command"]
    assert "-i models/blla.mlmodel" in cmd and "--resize new" in cmd


def test_assembly_reports_the_classes_the_model_will_carry(tmp_path):
    """What the output layer gets resized to."""
    keyed(tmp_path, "1-048")
    keyed(tmp_path, "1-049", "plate")
    zn.blot_all(tmp_path)
    rep = zn.assemble(tmp_path)
    assert rep["classes"] == "MainZone-P"
