"""An editor's leaf, and the two layers it is delivered as.

`edition/page-img/` holds a hand-made master, for `1-361` the foldout map, too large to
serve. `tools/build_leaf_layers.py` splits it into a linework PNG over a colour JPEG,
and the reading view stacks them. What is tested is the resolving and serving of that
pair, not the image processing.

Both or neither: half a pair still renders and looks like the map, without its names or
without its ethnic areas, so a missing half falls back to the master.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from conftest import write_captions

from harness import edition_ui as ui


def _exempt_lst(root: Path, *refs: str, kind: str = "map") -> None:
    """Rule these leaves, by default `map`, which is what `1-361` is."""
    p = root / "gt" / "zones" / f"_{kind}.lst"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(f"chukchi-{r}.xml\n" for r in refs), encoding="utf-8")


def _master(root: Path, ref: str) -> Path:
    from PIL import Image
    p = root / ui.PAGE_IMG / f"chukchi-{ref}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (40, 44), (200, 190, 170)).save(p)
    return p


def _layers(root: Path, ref: str, *, colour: bool = True,
            lines: bool = True) -> None:
    from PIL import Image
    d = root / ui.PAGE_IMG_LAYERS
    d.mkdir(parents=True, exist_ok=True)
    if colour:
        Image.new("RGB", (13, 15), (200, 190, 170)).save(
            d / f"chukchi-{ref}.colour.jpg")
    if lines:
        Image.new("RGBA", (40, 44), (42, 33, 24, 0)).save(
            d / f"chukchi-{ref}.lines.png")


def _raster(root: Path, ref: str) -> None:
    from PIL import Image
    p = root / "scans" / f"chukchi-{ref}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("L", (40, 44), 255).save(p)


def _readings(root: Path) -> None:
    """No captions. A no-op, kept to name the precondition at its call sites."""
    write_captions(root, {})


def _app(root):
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app
    return TestClient(create_app(root, Sessions(root=root), editor="edition"))


# -- resolution ---------------------------------------------------------------

def test_both_layers_present_resolves(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361")

    got = ui.leaf_layers("1-361", tmp_path)
    assert got is not None
    assert set(got) == {"colour", "lines"}
    assert got["colour"].name == "chukchi-1-361.colour.jpg"
    assert got["lines"].name == "chukchi-1-361.lines.png"


def test_half_a_pair_refuses(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361", lines=False)
    assert ui.leaf_layers("1-361", tmp_path) is None

    _layers(tmp_path, "1-361", colour=False)
    (tmp_path / ui.PAGE_IMG_LAYERS / "chukchi-1-361.colour.jpg").unlink()
    assert ui.leaf_layers("1-361", tmp_path) is None


def test_layers_without_a_master_resolve_to_nothing(tmp_path):
    """Nobody vouches for derived files whose source has gone."""
    _exempt_lst(tmp_path, "1-361")
    _layers(tmp_path, "1-361")
    assert ui.leaf_layers("1-361", tmp_path) is None


def test_a_non_exempt_page_is_refused_layers_and_master_alike(tmp_path):
    _master(tmp_path, "1-100")
    _layers(tmp_path, "1-100")
    assert ui.leaf_source("1-100", tmp_path)[0] is None
    assert ui.leaf_layers("1-100", tmp_path) is None


def test_the_pipeline_resolver_never_sees_an_editors_leaf(tmp_path):
    """`zones.scan_for` is what the segmenters, the ink checks and `views build fig-crops` resolve
    through. An upscaled leaf is manufactured evidence."""
    from harness import zones

    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361")
    _raster(tmp_path, "1-361")

    assert zones.scan_for("1-361", tmp_path) == \
        tmp_path / "scans" / "chukchi-1-361.png"
    assert ui.leaf_source("1-361", tmp_path)[0] is not None, "the leaf is there"


# -- serving ------------------------------------------------------------------

def test_each_layer_serves_with_its_own_media_type(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361")
    c = _app(tmp_path)

    colour = c.get("/edition/leaf/1-361/colour.jpg")
    assert colour.status_code == 200
    assert colour.headers["content-type"].startswith("image/jpeg")
    lines = c.get("/edition/leaf/1-361/lines.png")
    assert lines.status_code == 200
    assert lines.headers["content-type"].startswith("image/png")


def test_the_master_keeps_its_own_address(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361")

    r = _app(tmp_path).get("/edition/leaf/1-361.png")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/png")


@pytest.mark.parametrize("url", ["/edition/leaf/1-361", "/edition/leaf/1-361.jpg",
                                 "/edition/leaf/1-361/colour",
                                 "/edition/leaf/1-361/colour.png"])
def test_an_address_without_the_files_own_extension_names_the_right_one(
        tmp_path, url):
    """A static host types a file by its name, so any other spelling is refused."""
    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361")

    r = _app(tmp_path).get(url)
    assert r.status_code == 404
    assert ("/edition/leaf/1-361.png" in r.text
            or "/edition/leaf/1-361/colour.jpg" in r.text)


def test_an_unknown_layer_name_is_a_404_that_says_the_names(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361")

    r = _app(tmp_path).get("/edition/leaf/1-361/sepia.jpg")
    assert r.status_code == 404
    assert "colour" in r.text and "lines" in r.text


def test_missing_layers_point_at_the_command_that_builds_them(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _master(tmp_path, "1-361")

    r = _app(tmp_path).get("/edition/leaf/1-361/colour.jpg")
    assert r.status_code == 404
    assert "build_leaf_layers" in r.text


# -- the page -----------------------------------------------------------------

def test_the_exempt_page_stacks_the_pair_when_it_exists(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _readings(tmp_path)
    _master(tmp_path, "1-361")
    _layers(tmp_path, "1-361")
    _raster(tmp_path, "1-361")

    text = _app(tmp_path).get("/edition/page/1-361").text
    assert "leaf-mrc" in text
    assert "/edition/leaf/1-361/colour.jpg" in text
    assert "/edition/leaf/1-361/lines.png" in text
    # The scan and the master are both on the page beside it.
    assert "editor's version" in text
    assert "/edition/page/1-361.png" in text
    assert "/edition/leaf/1-361.png'" in text, "the master is reachable from the page"


def test_a_master_with_no_layers_still_shows_the_master(tmp_path):
    _exempt_lst(tmp_path, "1-361")
    _readings(tmp_path)
    _master(tmp_path, "1-361")
    _raster(tmp_path, "1-361")

    text = _app(tmp_path).get("/edition/page/1-361").text
    assert "leaf-mrc" not in text
    assert "/edition/leaf/1-361.png'" in text


def test_a_plain_exempt_page_is_untouched_by_any_of_this(tmp_path):
    _exempt_lst(tmp_path, "1-050")
    _readings(tmp_path)
    _raster(tmp_path, "1-050")

    text = _app(tmp_path).get("/edition/page/1-050").text
    assert "leaf-mrc" not in text
    assert "editor's version" not in text
    assert "/edition/page/1-050.png" in text
