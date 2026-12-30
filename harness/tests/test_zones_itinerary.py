"""`--itinerary`: walking a chosen work-list, a list file or a directory, instead of
scan order."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import write_scan

from harness import zones as zn
from harness import zones_config as zc
from harness import zones_ui as ui


def render_list_html(*a, **kw):
    """The work-list, through the template the server uses."""
    from harness.web import templates

    return templates.get_template("zones/list.html").render(
        **ui.list_context(*a, **kw), request=None)

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"


def cfg():
    return zc.load_config(PROJECT)


def make_scan(tmp_path: Path, ref: str, size=(2824, 3897)):
    write_scan(tmp_path, ref, size)


def lst(tmp_path: Path, name: str, refs) -> Path:
    p = tmp_path / name
    p.write_text("".join(f"chukchi-{r}.xml\n" for r in refs), encoding="utf-8")
    return p


def test_a_list_file_is_read_in_page_order(tmp_path):
    for r in ("1-019", "1-005", "2-100"):
        make_scan(tmp_path, r)
    p = lst(tmp_path, "work.lst", ["2-100", "1-019", "1-005"])
    assert zn.load_itinerary(p, tmp_path) == ["1-005", "1-019", "2-100"]


def test_a_directory_means_every_page_file_in_it(tmp_path):
    d = tmp_path / "seg"
    d.mkdir()
    for r in ("1-019", "1-005"):
        make_scan(tmp_path, r)
        (d / f"chukchi-{r}.xml").write_text("<alto/>", encoding="utf-8")
    assert zn.load_itinerary(d, tmp_path) == ["1-005", "1-019"]


def test_bare_refs_and_paths_are_read_too(tmp_path):
    for r in ("1-019", "1-005"):
        make_scan(tmp_path, r)
    p = tmp_path / "work.lst"
    p.write_text("1-019\ngt/seg/chukchi-1-005.xml\n", encoding="utf-8")
    assert zn.load_itinerary(p, tmp_path) == ["1-005", "1-019"]


def test_blank_lines_and_comments_are_ignored(tmp_path):
    make_scan(tmp_path, "1-019")
    p = tmp_path / "work.lst"
    p.write_text(
        "# the heterogeneous selection\n\nchukchi-1-019.xml\n\n", encoding="utf-8"
    )
    assert zn.load_itinerary(p, tmp_path) == ["1-019"]


def test_duplicates_collapse(tmp_path):
    make_scan(tmp_path, "1-019")
    p = lst(tmp_path, "work.lst", ["1-019", "1-019"])
    assert zn.load_itinerary(p, tmp_path) == ["1-019"]


def test_an_unparseable_line_is_refused_not_skipped(tmp_path):
    """A dropped entry is a page reported as covered and never visited."""
    make_scan(tmp_path, "1-019")
    p = tmp_path / "work.lst"
    p.write_text("chukchi-1-019.xml\nnot-a-ref\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not a page ref"):
        zn.load_itinerary(p, tmp_path)


def test_a_ref_with_no_raster_is_refused_up_front(tmp_path):
    """Rather than halfway through a keying session, on the page itself."""
    make_scan(tmp_path, "1-019")
    p = lst(tmp_path, "work.lst", ["1-019", "9-999"])
    with pytest.raises(ValueError, match="no raster for 9-999"):
        zn.load_itinerary(p, tmp_path)


def test_a_missing_itinerary_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no itinerary"):
        zn.load_itinerary("nope.lst", tmp_path)


# ------------------------------------------------------------- navigation


def test_the_arrow_keys_follow_the_list_not_scan_order(tmp_path):
    for r in ("1-005", "1-006", "1-007", "1-019"):
        make_scan(tmp_path, r)
    itin = ["1-005", "1-019"]
    st = ui.page_state("1-005", tmp_path, cfg(), itinerary=itin)
    assert st["next"] == "1-019"  # not 1-006
    assert (st["index"], st["total"]) == (1, 2)
    assert st["on_list"] is True


def test_a_page_off_the_list_still_opens_but_has_no_neighbours(tmp_path):
    for r in ("1-005", "1-006", "1-019"):
        make_scan(tmp_path, r)
    st = ui.page_state("1-006", tmp_path, cfg(), itinerary=["1-005", "1-019"])
    assert st["on_list"] is False
    assert st["prev"] is None and st["next"] is None


def test_progress_counts_the_keyed_pages_on_the_list(tmp_path):
    for r in ("1-005", "1-019", "1-020"):
        make_scan(tmp_path, r)
    zn.save_zones("1-019", [], tmp_path, split="plate")
    st = ui.page_state("1-005", tmp_path, cfg(), itinerary=["1-005", "1-019", "1-020"])
    assert st["done"] == 1 and st["total"] == 3


def test_without_an_itinerary_navigation_is_scan_order(tmp_path):
    for r in ("1-005", "1-006"):
        make_scan(tmp_path, r)
    assert ui.page_state("1-005", tmp_path, cfg())["next"] == "1-006"


# ------------------------------------------------------------- scoped sweep


def test_a_scoped_sweep_reports_unkeyed_pages_as_rows(tmp_path):
    """A sweep listing only finished pages would call a half-done selection complete."""
    for r in ("1-005", "1-019", "1-020"):
        make_scan(tmp_path, r)
    zn.save_zones("1-019", [], tmp_path, split="plate")
    summary, rows = zn.validate_corpus(
        tmp_path, cfg(), refs=["1-005", "1-019", "1-020"]
    )
    assert summary["pages"] == 3
    assert summary["keyed"] == 1 and summary["todo"] == 2
    assert [r["ref"] for r in rows] == ["1-005", "1-019", "1-020"]
    # One fixed key set, which TOON needs, over mixed rows too.
    assert len({frozenset(r) for r in rows}) == 1


# -------------------------------------------------------------- the list view


def test_the_list_shows_every_page_on_the_itinerary(tmp_path):
    for r in ("1-005", "1-019", "1-020"):
        make_scan(tmp_path, r)
    zn.save_zones("1-019", [], tmp_path, split="plate")
    h = render_list_html(tmp_path, cfg(), ["1-005", "1-019", "1-020"], "work")
    for r in ("1-005", "1-019", "1-020"):
        assert f"/?ref={r}" in h
    assert "3 pages" in h and "1 keyed" in h and "2 to do" in h


def test_the_list_states_each_page(tmp_path):
    for r in ("1-005", "1-019"):
        make_scan(tmp_path, r)
    zn.save_zones("1-019", [], tmp_path, split="plate")
    h = render_list_html(tmp_path, cfg(), ["1-005", "1-019"], "work")
    # Once each, in the page's own row: the style rules are in `worklist.css`.
    assert h.count("s-todo") == 1
    assert h.count("s-ok") == 1


def test_the_list_marks_the_page_you_came_from(tmp_path):
    for r in ("1-005", "1-019"):
        make_scan(tmp_path, r)
    h = render_list_html(
        tmp_path, cfg(), ["1-005", "1-019"], "work", current="1-019"
    )
    assert "class='here'" in h


def test_the_list_falls_back_to_the_store_with_no_itinerary(tmp_path):
    make_scan(tmp_path, "1-019")
    zn.save_zones("1-019", [], tmp_path, split="plate")
    h = render_list_html(tmp_path, cfg())
    assert "1 pages" in h and "/?ref=1-019" in h


def keyed(tmp_path, ref="1-019"):
    """A page with a zone on it; the ink column reads `skip` for any other."""
    zn.save_zones(
        ref,
        [{"label": "MainZone-P", "x0": 500, "y0": 600, "x1": 2278, "y1": 1200}],
        tmp_path,
    )


def test_the_list_shows_the_recorded_ink_verdict(tmp_path):
    """The check is too slow to run for the list, which reads what keying wrote down."""
    make_scan(tmp_path, "1-019")
    keyed(tmp_path)
    zn.record_ink(
        "1-019",
        {
            "ink_checked": True,
            "uncovered": [{"vpos": 3400, "height": 60, "exempted": False}],
            "warnings": [],
        },
        tmp_path,
    )
    h = render_list_html(tmp_path, cfg(), ["1-019"], "work")
    assert "<th>ink</th>" in h
    assert "data-ref='1-019' data-ink='ink'" in h and "1 band" in h


def test_an_unchecked_page_reads_as_unknown_not_clean(tmp_path):
    make_scan(tmp_path, "1-019")
    keyed(tmp_path)
    h = render_list_html(tmp_path, cfg(), ["1-019"], "work")
    assert "data-ref='1-019' data-ink='unknown'" in h
    assert "check ink · 1 page" in h  # the explicit, and only, way to run it


def test_a_page_still_to_do_is_never_queued_for_a_check(tmp_path):
    """It has no zones, so there is nothing for ink to be left over from."""
    make_scan(tmp_path, "1-005")
    h = render_list_html(tmp_path, cfg(), ["1-005"], "work")
    assert "data-ref='1-005' data-ink='skip'" in h
    assert "check ink" not in h


def test_the_ink_filter_is_offered(tmp_path):
    make_scan(tmp_path, "1-005")
    h = render_list_html(tmp_path, cfg(), ["1-005"], "work")
    assert "data-ink='ink'>uncovered ink" in h


def test_an_unscoped_sweep_still_reports_only_keyed_pages(tmp_path):
    for r in ("1-005", "1-019"):
        make_scan(tmp_path, r)
    zn.save_zones("1-019", [], tmp_path, split="plate")
    summary, rows = zn.validate_corpus(tmp_path, cfg())
    assert [r["ref"] for r in rows] == ["1-019"]
    assert summary["todo"] == 0
