"""The derived-tree registry: the shared linking, and the absent/empty distinction.

A missing farm was never built, and is refused; a missing store is an empty record.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from conftest import write_scan

from harness import farms as F
from harness.paths import all_refs

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"


# ------------------------------------------------------------- the mechanics

def test_a_link_is_relative_so_it_survives_a_clone(tmp_path):
    (tmp_path / "store").mkdir()
    target = tmp_path / "store" / "page.xml"
    target.write_text("x")
    view = tmp_path / "view"
    view.mkdir()

    F.relink(view / "page.xml", target)
    assert (view / "page.xml").readlink() == Path("../store/page.xml")


def test_relinking_replaces_rather_than_raising(tmp_path):
    (tmp_path / "store").mkdir()
    for n in ("a.xml", "b.xml"):
        (tmp_path / "store" / n).write_text("x")
    view = tmp_path / "view"
    view.mkdir()

    F.relink(view / "page.xml", tmp_path / "store" / "a.xml")
    F.relink(view / "page.xml", tmp_path / "store" / "b.xml")
    assert (view / "page.xml").readlink() == Path("../store/b.xml")


def test_resolve_false_keeps_a_link_to_a_link(tmp_path):
    """Both links open the same bytes, so only `readlink` can tell them apart."""
    (tmp_path / "store").mkdir()
    real = tmp_path / "store" / "page.xml"
    real.write_text("x")
    (tmp_path / "view").mkdir()
    F.relink(tmp_path / "view" / "page.xml", real)
    (tmp_path / "farm").mkdir()

    F.relink(tmp_path / "farm" / "page.xml", tmp_path / "view" / "page.xml",
             resolve=False)
    assert (tmp_path / "farm" / "page.xml").readlink() == Path("../view/page.xml")
    assert (tmp_path / "farm" / "page.xml").read_text() == "x"

    F.relink(tmp_path / "farm" / "page.xml", tmp_path / "view" / "page.xml")
    assert (tmp_path / "farm" / "page.xml").readlink() == Path("../store/page.xml")


def test_rebuild_prunes_what_the_criterion_no_longer_selects(tmp_path):
    (tmp_path / "store").mkdir()
    for n in ("a.xml", "b.xml"):
        (tmp_path / "store" / n).write_text("x")
    farm = tmp_path / "farm"

    F.rebuild(farm, {n: tmp_path / "store" / n for n in ("a.xml", "b.xml")},
              "*.xml")
    rep = F.rebuild(farm, {"a.xml": tmp_path / "store" / "a.xml"}, "*.xml")

    assert rep["removed"] == 1
    assert rep["linked"] == 1
    assert not (farm / "b.xml").exists()


def test_a_prune_pattern_does_not_eat_the_other_kind(tmp_path):
    """`scans/w-ocr/` holds PNGs and XMLs and is swept once per kind."""
    (tmp_path / "store").mkdir()
    (tmp_path / "store" / "p.png").write_text("x")
    (tmp_path / "store" / "p.xml").write_text("x")
    farm = tmp_path / "farm"

    F.rebuild(farm, {"p.png": tmp_path / "store" / "p.png"}, "*.png")
    F.rebuild(farm, {"p.xml": tmp_path / "store" / "p.xml"}, "*.xml")

    assert (farm / "p.png").exists() and (farm / "p.xml").exists()


# ------------------------------------------------------------ absent vs empty

def test_require_names_the_command_that_builds_it(tmp_path):
    with pytest.raises(FileNotFoundError) as e:
        F.require(tmp_path, F.W_FIGS)
    assert "views build" in str(e.value)
    assert F.W_FIGS in str(e.value)


def test_require_returns_the_path_when_it_is_there(tmp_path):
    (tmp_path / F.W_FIGS).mkdir(parents=True)
    assert F.require(tmp_path, F.W_FIGS) == tmp_path / F.W_FIGS


def test_require_is_silent_about_a_missing_store(tmp_path):
    """A fresh clone has predicted nothing yet, which is no defect."""
    assert F.require(tmp_path, "mz/ocr") == tmp_path / "mz/ocr"


def test_the_same_function_refuses_a_farm_and_tolerates_a_store(tmp_path):
    """Both halves in one test, since either alone looks like an inconsistency to tidy
    away."""
    with pytest.raises(FileNotFoundError, match="scans extract"):
        all_refs(tmp_path, F.SCANS)             # a farm: never built
    assert all_refs(tmp_path, "mz/ocr") == []   # a store: nothing predicted yet
    assert all_refs(tmp_path, "gt/ocr") == []   # a store: nothing keyed yet


def test_the_store_enumerators_stay_permissive(tmp_path):
    from harness.recognize import MZDIR as OMZ
    from harness.recognize import ocr_refs
    from harness.zones import MZDIR as ZMZ
    from harness.zones import zone_refs

    assert zone_refs(tmp_path, ZMZ) == []
    assert ocr_refs(tmp_path, OMZ) == []


def test_farm_for_matches_the_path_exactly_never_a_parent(tmp_path):
    """`scans/` and `scans/w-figs/` are different farms."""
    assert F.farm_for("scans").name == "scans"
    assert F.farm_for("scans/w-figs").name == "w-figs"
    assert F.farm_for("gt/ocr") is None
    assert F.farm_for("scans/chukchi-1-048.png") is None


# ------------------------------------------------------------------ the survey

def test_survey_reports_absent_rather_than_empty(tmp_path):
    rows = {r["farm"]: r for r in F.survey(tmp_path)}
    assert rows["w-figs"]["state"] == "absent"
    assert rows["w-figs"]["entries"] == 0


def test_survey_will_not_call_a_verdict_it_cannot_compute(tmp_path):
    """This repo has no criterion for what `scans/` should hold."""
    (tmp_path / "scans").mkdir()
    row = {r["farm"]: r for r in F.survey(tmp_path)}["scans"]
    assert row["state"] == "?"
    assert row["verified"] == "none"


def test_the_raster_farm_never_claims_its_content_was_checked(tmp_path):
    """Its membership is known and its freshness is not: a figure ALTO corrected after
    the blot leaves a raster still showing the figure."""
    row = {f.name: f for f in F.FARMS}["w-figs-blotted"]
    assert row.verified == "membership"
    assert row.verified != "membership+content"


def test_a_page_promoted_to_gt_makes_the_selection_stale_then_ok(tmp_path):
    (tmp_path / "gt" / "ocr").mkdir(parents=True)
    for ref in ("1-048", "1-060"):
        write_scan(tmp_path, ref)
        (tmp_path / "gt" / "ocr" / f"chukchi-{ref}.xml").write_text("<x/>")

    # As built when the store held only one page.
    F.rebuild(tmp_path / F.W_OCR,
              {"chukchi-1-048.png": tmp_path / "scans" / "chukchi-1-048.png"},
              "chukchi-*.png")
    F.rebuild(tmp_path / F.W_OCR,
              {"chukchi-1-048.xml": tmp_path / "gt" / "ocr" / "chukchi-1-048.xml"},
              "chukchi-*.xml")

    assert {r["farm"]: r for r in F.survey(tmp_path)}["w-ocr"]["state"] == "stale"
    F.build("w-ocr", tmp_path)
    assert {r["farm"]: r for r in F.survey(tmp_path)}["w-ocr"]["state"] == "ok"
    assert (tmp_path / F.W_OCR / "chukchi-1-060.xml").readlink() == \
        Path("../../gt/ocr/chukchi-1-060.xml")


def test_a_non_page_file_beside_the_altos_is_not_a_page(tmp_path):
    """One name the glob rejects, and one it accepts that `norm_ref` cannot parse, the
    only way to reach the `except ValueError`."""
    (tmp_path / "gt" / "ocr").mkdir(parents=True)
    (tmp_path / "gt" / "ocr" / "chukchi-1-048.xml").write_text("<x/>")
    (tmp_path / "gt" / "ocr" / "METS.xml").write_text("<x/>")        # glob
    (tmp_path / "gt" / "ocr" / "chukchi-draft.xml").write_text("<x/>")  # guard
    pngs, xmls = F._w_ocr_wanted(tmp_path)
    assert set(xmls) == {"chukchi-1-048.xml"}


def test_there_is_no_view_farm(tmp_path):
    """A view over `gt/` and `mz/` would blend their ranks, so every read names a store."""
    assert not any(f.kind == "view" for f in F.FARMS)
    assert F.farm_for("ocr") is None and F.farm_for("zones") is None
    assert F.require(tmp_path, "ocr") == tmp_path / "ocr"


def test_a_builder_whose_source_is_absent_is_skipped_with_a_row(tmp_path):
    """The blot builder opens rasters, which a clone lacks; dying there would leave the
    sweep half done."""
    (tmp_path / "gt" / "fig").mkdir(parents=True)
    rep = F.build("w-figs-blotted", tmp_path)
    assert rep["skipped"] == "no scans/"
    assert rep["linked"] == 0


def test_a_selection_still_builds_with_no_scans(tmp_path):
    """`w-figs` points at rasters and opens none, so its links may dangle."""
    (tmp_path / "gt" / "fig").mkdir(parents=True)
    (tmp_path / "gt" / "fig" / "chukchi-1-048.xml").write_text("<x/>")
    rep = F.build("w-figs", tmp_path)
    assert rep["skipped"] == ""
    assert rep["linked"] == 1
    link = tmp_path / F.W_FIGS / "chukchi-1-048.png"
    assert link.is_symlink() and not link.exists()


# --------------------------------------------------- the registry vs .gitignore

def test_every_farm_is_gitignored():
    """Asked of git and not of the file's lines, since the farms under `scans/` are
    covered by the parent's rule."""
    for farm in F.FARMS:
        probe = f"{farm.path}/probe.png"
        r = subprocess.run(["git", "check-ignore", "-q", probe],
                           cwd=PROJECT, capture_output=True)
        assert r.returncode == 0, f"{farm.path} is a farm but is not gitignored"


# ---------------------------------------------------------- the farm selector

def test_all_expands_to_the_pool_it_was_asked_about():
    """`check` reports `scans/` and `train/`, which `build` cannot make."""
    assert F.select([F.ALL]) == F.NAMES
    assert F.select([F.ALL], buildable_only=True) == F.BUILDABLE
    assert "scans" in F.select([F.ALL]) and "scans" not in F.BUILDABLE


def test_a_selection_comes_back_in_registry_order():
    assert F.select(["w-ocr", "w-figs"], buildable_only=True) == ("w-figs", "w-ocr")
    assert F.select(["w-ocr", "w-ocr"], buildable_only=True) == ("w-ocr",)


def test_a_bare_build_is_a_usage_error_not_a_build_of_everything():
    """Rebuilding the blot tree repaints every page with a figure."""
    r = subprocess.run(["uv", "run", "harness", "views", "build"],
                       cwd=PROJECT, capture_output=True, text=True)
    assert r.returncode == 2
    assert "--all" in r.stderr


def test_check_gates_only_over_the_farms_it_was_asked_about(tmp_path):
    (tmp_path / "gt" / "fig").mkdir(parents=True)
    (tmp_path / "gt" / "fig" / "chukchi-1-048.xml").write_text("<x/>")
    write_scan(tmp_path, "1-048")
    F.build("w-figs", tmp_path)                     # w-figs is now ok; nothing else exists
    rows = {r["farm"]: r for r in F.survey(tmp_path)}
    assert rows["w-figs"]["state"] == "ok"
    assert rows["w-ocr"]["state"] == "absent"       # would gate, if asked about


# ------------------------------------------------------- the leaf-kind farms

def test_every_leaf_kind_has_a_farm_and_no_farm_outlives_a_kind():
    """`farms._LEAF_KINDS` is a copy of `zones.LEAF_KINDS`."""
    from harness.zones import LEAF_KINDS
    assert F._LEAF_KINDS == LEAF_KINDS
    for kind in LEAF_KINDS:
        assert F.BY_NAME[kind].path == f"{F.SCANS}/{kind}"
        assert F.BY_NAME[kind].kind == "select"


def test_a_leaf_farm_holds_the_leaves_ruled_that_kind(tmp_path):
    from harness import zones as zn
    for ref in ("1-049", "1-050"):
        write_scan(tmp_path, ref, (2824, 3897))
    zn.save_zones("1-049", [], tmp_path, split="plate")
    zn.save_zones("1-050", [], tmp_path, split="blank")

    F.build("plate", tmp_path)
    F.build("blank", tmp_path)
    rows = {r["farm"]: r for r in F.survey(tmp_path)}
    assert (rows["plate"]["state"], rows["plate"]["entries"]) == ("ok", 1)
    assert (rows["blank"]["state"], rows["blank"]["entries"]) == ("ok", 1)
    assert (tmp_path / "scans" / "plate" / "chukchi-1-049.png").exists()


def test_re_ruling_a_leaf_moves_it_rather_than_leaving_it_in_both(tmp_path):
    from harness import zones as zn
    write_scan(tmp_path, "1-049", (2824, 3897))
    zn.save_zones("1-049", [], tmp_path, split="plate")
    F.build("plate", tmp_path)

    zn.set_split("1-049", "blank", tmp_path)
    assert {r["farm"]: r["state"] for r in F.survey(tmp_path)}["plate"] == "stale"
    F.build("plate", tmp_path)
    F.build("blank", tmp_path)
    assert not (tmp_path / "scans" / "plate" / "chukchi-1-049.png").exists()
    assert (tmp_path / "scans" / "blank" / "chukchi-1-049.png").exists()
