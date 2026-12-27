"""`review/<ref>/` layout, and the derived-file list that `paths.DERIVED` and
`.gitignore` must share. Everything not listed as derived is tracked, so a newly authored
file cannot go untracked unnoticed.
"""

from pathlib import Path

import pytest

from harness.paths import (
    DERIVED,
    crops_dir,
    decisions_path,
    html_path,
    proposal_path,
    review_dir,
    sheets_dir,
    zoom_dir,
)

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"


RULE = "/*/review/*/"


def gitignored_review_names():
    """The `review/*/…` entries the workspace's `.gitignore` treats as derived."""
    out = set()
    for line in (REPO / "jesup/.gitignore").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(RULE) and not line.startswith(RULE + "*"):
            out.add(line[len(RULE) :].rstrip("/"))
    return out


#: Ignored and not derived: a translator's draft, which `translation put` installs and
#: removes, and which `harness clean` must never delete unfinished.
DRAFTS = {"translation.json"}


def test_derived_matches_gitignore():
    assert set(DERIVED) == gitignored_review_names() - DRAFTS
    assert not DRAFTS & set(DERIVED)


def test_every_derived_dir_is_gitignored():
    ignored = gitignored_review_names()
    for name in DERIVED:
        assert name in ignored, f"{name!r} is in DERIVED but not ignored"


def test_authored_files_are_not_in_derived():
    """`proposal.json` is a reading and `decision.json` an editorial act; neither can be
    regenerated."""
    assert "proposal.json" not in DERIVED
    assert "decision.json" not in DERIVED


@pytest.mark.parametrize(
    "builder,expected",
    [
        (proposal_path, "proposal.json"),
        (decisions_path, "decision.json"),
        (html_path, "review.html"),
    ],
)
def test_file_builders_land_in_the_pages_own_directory(builder, expected, tmp_path):
    p = builder("1-48", tmp_path)
    assert p.parent == tmp_path / "review" / "1-048"
    assert p.name == expected


@pytest.mark.parametrize(
    "builder,expected",
    [
        (crops_dir, "crops"),
        (sheets_dir, "sheets"),
        (zoom_dir, "zoom"),
    ],
)
def test_dir_builders_land_in_the_pages_own_directory(builder, expected, tmp_path):
    p = builder("1-48", tmp_path)
    assert p == tmp_path / "review" / "1-048" / expected


def test_builders_normalize_the_ref():
    """One directory per page, whichever spelling of the ref reached the CLI."""
    assert review_dir("1-48", Path(".")) == review_dir("1-048", Path("."))


def test_builders_reject_a_bare_integer():
    with pytest.raises(ValueError):
        review_dir("48", Path("."))


# --- the third disposition: ignored, but never cleaned ----------------------


def test_page_link_is_not_derived():
    """`page.png` is ignored but must survive `reading clean`, which deletes DERIVED."""
    assert "page.png" not in DERIVED


def test_page_link_is_gitignored_by_a_star_shaped_rule():
    """`scans/` is not in git, so a tracked link would dangle in every clone. The pattern
    must be `review/*/*`-shaped, or `test_derived_matches_gitignore` would demand that
    `page.png` join DERIVED."""
    text = (REPO / "jesup/.gitignore").read_text(encoding="utf-8")
    assert RULE + "*.png" in text.split()
    assert "page.png" not in gitignored_review_names()


def test_tei_is_a_store_and_never_a_farm():
    """Callers read a file in `tei/` as the edition's page, and a link looks like one to
    all of them."""
    store = PROJECT / "tei"
    if not store.is_dir():
        pytest.skip("no tei store in this checkout")
    links = sorted(p.name for p in store.glob("*.xml") if p.is_symlink())
    assert links == [], f"tei/ is a store, not a view over mz/tei/: {links}"


def test_page_link_is_relative_and_points_at_the_raster(tmp_path):
    """Relative, so it survives a clone to a different path."""
    from harness.paths import ensure_page_link, page_link

    scan = tmp_path / "scans" / "chukchi-1-048.png"
    scan.parent.mkdir(parents=True)
    scan.write_bytes(b"\x89PNG")
    link = ensure_page_link("1-48", tmp_path)
    assert link == page_link("1-048", tmp_path)
    assert link.is_symlink()
    import os

    assert not os.path.isabs(os.readlink(link))
    assert link.resolve() == scan.resolve()


def test_no_link_is_made_without_a_raster(tmp_path):
    """A dangling link would read as a missing scan."""
    from harness.paths import ensure_page_link

    assert ensure_page_link("1-048", tmp_path) is None
    assert not (tmp_path / "review" / "1-048").exists()


def test_clean_leaves_the_link_and_the_authored_files(tmp_path):
    from harness.paths import clean as clean_page
    from harness.paths import ensure_page_link, review_dir

    scan = tmp_path / "scans" / "chukchi-1-048.png"
    scan.parent.mkdir(parents=True)
    scan.write_bytes(b"\x89PNG")
    d = review_dir("1-048", tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.json").write_text("{}", encoding="utf-8")
    for name in DERIVED:
        p = d / name
        p.mkdir() if not name.endswith(".html") else p.write_text("x")
    ensure_page_link("1-048", tmp_path)

    clean_page("1-048", tmp_path)
    assert not (d / "crops").exists()
    assert (d / "page.png").is_symlink()
    assert (d / "proposal.json").exists()


def test_page_dirs_takes_only_ref_shaped_children(tmp_path):
    """`review/` holds the dispatch queue and its claims as well as pages."""
    from harness.paths import page_dirs, page_refs_under

    r = tmp_path / "review"
    for name in ("1-048", "1-9", "2-030", "_claims", "notes"):
        (r / name).mkdir(parents=True)
    (r / "_queue.txt").write_text("1-048\n", encoding="utf-8")

    assert [d.name for d in page_dirs(tmp_path)] == ["1-9", "1-048", "2-030"]
    # Ordered by (part, index), not by string.
    assert page_refs_under(tmp_path) == ["1-009", "1-048", "2-030"]


def test_page_dirs_on_a_repo_with_no_review_tree(tmp_path):
    """Empty, not an error: nothing waiting is a true answer."""
    from harness.paths import page_dirs

    assert page_dirs(tmp_path) == []


# --- a masked figure says what it is ----------------------------------------

FIG_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _figured_page(tmp_path, ref: str = "1-048", w: int = 900, h: int = 700):
    """A page with one line and one declared figure, by default big enough for the
    placard."""
    from PIL import Image

    (tmp_path / "scans").mkdir(parents=True, exist_ok=True)
    Image.new("L", (1200, 1600), 255).save(tmp_path / "scans" / f"chukchi-{ref}.png")

    ocr = tmp_path / "gt" / "ocr"
    ocr.mkdir(parents=True, exist_ok=True)
    (ocr / f"chukchi-{ref}.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{FIG_NS}"><Layout>'
        '<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        'WIDTH="1200" HEIGHT="1600"><TextBlock ID="b1">'
        '<TextLine ID="l0" HPOS="100" VPOS="120" WIDTH="900" HEIGHT="50">'
        '<String CONTENT="a line" HPOS="100" VPOS="120" WIDTH="900" HEIGHT="50"/>'
        "</TextLine></TextBlock></PrintSpace></Page></Layout></alto>",
        encoding="utf-8")

    fig = tmp_path / "gt" / "fig"
    fig.mkdir(parents=True, exist_ok=True)
    (fig / f"chukchi-{ref}.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{FIG_NS}"><Layout>'
        '<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        'WIDTH="1200" HEIGHT="1600">'
        f'<TextBlock ID="g1" TAGREFS="GT1" HPOS="150" VPOS="400" WIDTH="{w}" '
        f'HEIGHT="{h}"/></PrintSpace></Page></Layout>'
        '<Tags><OtherTag ID="GT1" TYPE="type" LABEL="GraphicZone"/></Tags>'
        "</alto>", encoding="utf-8")
    return tmp_path


def test_a_masked_figure_carries_its_placard(tmp_path):
    """`reading numbered` paints figures out, because the artwork eats the image's token budget
    and raises false baselines. Left blank, the gap would read as empty paper."""
    from PIL import Image

    from harness.lines import FIG_FILL, FIG_INK, write_numbered_page

    root = _figured_page(tmp_path)
    res = write_numbered_page("1-048", root / "numbered.png", root, "gt/ocr")
    img = Image.open(res["path"]).convert("L")
    hist = img.histogram()
    assert hist[FIG_FILL] > 5000, "the figure box is not filled with the placard grey"
    assert hist[FIG_INK] > 200, "the placard carries no lettering"


def test_a_figure_too_small_for_the_placard_keeps_the_grey(tmp_path):
    """A box too small for the smallest type still shows that something was removed."""
    from PIL import Image

    from harness.lines import FIG_FILL, write_numbered_page

    root = _figured_page(tmp_path, w=80, h=60)
    res = write_numbered_page("1-048", root / "numbered.png", root, "gt/ocr")
    page = Image.open(res["path"]).convert("L")
    img = page.crop((0, 300, page.width, page.height))     # below the numbered line
    box = img.point(lambda v: 255 if v == FIG_FILL else 0).getbbox()
    assert box is not None, "nothing shows where the figure was"
    assert img.crop(box).getextrema() == (FIG_FILL, FIG_FILL), "lettering in the box"
    assert box[2] - box[0] >= 80 and box[3] - box[1] >= 60
