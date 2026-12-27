"""`ocr edit` — what it refuses, and what one save leaves behind.

A box in no zone is refused: ink that no region covers is a defect in the zoning, so the
refusal names `zones edit`. The client checks the same rule, but the server's refusal is
the guard, and is what is tested here.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from PIL import Image

from harness import corrections as corr
from harness import zones as zn
from harness.lines_ui import page_state, save_payload


def client(root, walk=None, cur="1-048"):
    """The editor over a `TestClient`, with a session as a verb would set one. Only the
    response has the template, the state blob and the mount prefix together."""
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    session = {"start": cur, "store": "gt/ocr",
               "itinerary": walk or [cur], "itinerary_name": "unsettled"}
    app = create_app(root, Sessions(root=root, by_editor={"lines": session}),
                     editor="lines")
    return TestClient(app)

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
IN_ZONE = {"x0": 300, "y0": 620, "x1": 420, "y1": 660}
OUT_OF_ZONE = {"x0": 300, "y0": 1400, "x1": 420, "y1": 1440}


def _zones(root: Path, ref: str = "1-048") -> None:
    d = root / "gt" / "zones"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"chukchi-{ref}.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        '<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        'WIDTH="1200" HEIGHT="1600">'
        '<TextBlock ID="z1" TAGREFS="BT1" HPOS="80" VPOS="600" WIDTH="1040" '
        'HEIGHT="120"/></PrintSpace></Page></Layout>'
        '<Tags><OtherTag ID="BT1" TYPE="type" LABEL="RunningTitleZone"/></Tags>'
        "</alto>", encoding="utf-8")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "scans").mkdir()
    Image.new("RGB", (1200, 1600), "white").save(
        tmp_path / "scans" / "chukchi-1-048.png")
    (tmp_path / "config").mkdir(exist_ok=True)
    from conftest import write_zone_config
    write_zone_config(tmp_path)
    from harness.lines_config import config_path
    shutil.copy(config_path(Path(".")), tmp_path / "config")
    alto = tmp_path / "gt" / "ocr" / "chukchi-1-048.xml"
    alto.parent.mkdir(parents=True)
    alto.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        '<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        'WIDTH="1200" HEIGHT="1600"><TextBlock ID="b1">'
        '<TextLine ID="l0" HPOS="100" VPOS="900" WIDTH="800" HEIGHT="60">'
        '<String CONTENT="x" HPOS="100" VPOS="900" WIDTH="800" HEIGHT="60"/>'
        "</TextLine></TextBlock></PrintSpace></Page></Layout></alto>",
        encoding="utf-8")
    return tmp_path


def _save(root, lines=(), ink=(), **extra):
    return save_payload({"ref": "1-048", "lines": list(lines),
                         "ink_exempt": list(ink), **extra}, root, "gt/ocr")


def _save_bare(root, payload):
    """A payload with only the keys named: `_save`'s defaults would hide the difference
    between an absent key and an empty one."""
    return save_payload({"ref": "1-048", **payload}, root, "gt/ocr")


def test_a_page_with_no_zoning_is_refused_outright(root):
    """This editor finds lines dropped inside declared regions, so zoning comes first."""
    with pytest.raises(ValueError) as e:
        _save(root, [IN_ZONE])
    assert "zones edit" in str(e.value)
    assert not corr.lines_path("1-048", root).exists()


def test_a_box_in_no_zone_is_refused_and_names_the_zone_editor(root):
    _zones(root)
    with pytest.raises(ValueError) as e:
        _save(root, [OUT_OF_ZONE])
    msg = str(e.value)
    assert "no zone" in msg
    assert "zones edit" in msg
    assert "missed a region" in msg


def test_nothing_is_written_when_one_box_is_refused(root):
    _zones(root)
    with pytest.raises(ValueError):
        _save(root, [IN_ZONE, OUT_OF_ZONE])
    assert corr.load_lines("1-048", root) == []


def test_a_box_inside_a_zone_saves(root):
    _zones(root)
    res = _save(root, [IN_ZONE])
    assert res["lines"] == 1
    assert [c["y0"] for c in corr.load_lines("1-048", root)] == [620]


def test_a_ruling_needs_a_reason(root):
    _zones(root)
    with pytest.raises(ValueError, match="no reason"):
        _save(root, [IN_ZONE], [{"y0": 1000, "y1": 1040, "note": "  "}])


def test_a_ruling_lands_in_the_line_layer_only(root):
    """The zone layer is shown here, never written."""
    _zones(root)
    _save(root, [IN_ZONE], [{"y0": 1000, "y1": 1040, "note": "printed rule"}])
    assert corr.load_ink_exempt(root).get("1-048")
    assert zn.load_ink_exempt(root) == {}


def test_the_save_reports_what_is_left_not_what_was_sent(root):
    """Re-measured from the store after the write."""
    _zones(root)
    res = _save(root, [IN_ZONE])
    assert "live_bands" in res and isinstance(res["bands"], int)


def test_the_state_carries_both_ruling_layers(root):
    _zones(root)
    zn.set_ink_exempt("1-048", [{"y0": 1500, "y1": 1540, "note": "smudge"}], root)
    _save(root, [IN_ZONE], [{"y0": 1000, "y1": 1040, "note": "printed rule"}])

    st = page_state("1-048", root, "gt/ocr")
    assert [e["note"] for e in st["zone_exempt"]] == ["smudge"]
    assert [e["note"] for e in st["line_exempt"]] == ["printed rule"]


def test_a_correction_reaches_the_state_as_its_own_layer(root):
    _zones(root)
    _save(root, [IN_ZONE])
    st = page_state("1-048", root, "gt/ocr")
    assert len(st["corr"]) == 1
    assert st["corr"][0]["y0"] == 620
    assert [line["y0"] for line in st["lines"]] == [900]


def test_a_correction_carries_its_own_geometry_whatever_the_store_order(root):
    """The overlay joins fragments to boxes by id, not position; a crossed join puts one
    line's text on another's box. Reading order and `(y0, x0)` agree for most fixtures,
    so the store's order is reversed here to make them differ."""
    _zones(root)
    _save(root, [{"x0": 300, "y0": 620, "x1": 420, "y1": 660},
                 {"x0": 500, "y0": 640, "x1": 620, "y1": 680}])

    forward = page_state("1-048", root, "gt/ocr")["corr"]
    assert len(forward) == 2

    real = corr.load_lines
    try:
        corr.load_lines = lambda ref, r: list(reversed(real(ref, r)))
        reversed_ = page_state("1-048", root, "gt/ocr")["corr"]
    finally:
        corr.load_lines = real

    by_id = {c["id"]: (c["y0"], c["x0"], c["text"]) for c in forward}
    assert by_id == {c["id"]: (c["y0"], c["x0"], c["text"]) for c in reversed_}, \
        "a fragment's geometry followed its position rather than its id"


def test_the_overlay_box_does_not_leak_its_join_key(root):
    _zones(root)
    _save(root, [IN_ZONE])
    st = page_state("1-048", root, "gt/ocr")
    assert all("line_id" not in b for b in st["corr"] + st["lines"])


def test_the_page_says_when_it_has_no_zoning(root):
    html = client(root).get("/lines/?ref=1-048").text
    assert "no zoning" in html
    assert "zones edit" in html


def test_every_bound_action_has_a_row_and_a_handler(root):
    """The help panel's rows are in a template and the dispatch in a static file."""
    import re
    from pathlib import Path as P

    from harness.lines_ui import ACTION_NAMES

    html = client(root).get("/lines/?ref=1-048").text
    js = (P(__file__).resolve().parent.parent / "web/static/js/lines.js").read_text(encoding="utf-8")
    # The dispatch table is an object literal: `rule_band: () => …`.
    dispatched = set(re.findall(r"^\s{2}(\w+):", js, re.M))
    for name in ACTION_NAMES:
        assert f'data-act="{name}"' in html, f"{name} has no row in the panel"
        assert name in dispatched, f"{name} is listed but nothing dispatches it"


def test_every_required_action_is_named_so_the_panel_draws_it():
    """The panel draws a row only for a named action, so a bound one without a name would
    be a key with no row."""
    from harness.lines_config import REQUIRED_ACTIONS
    from harness.lines_ui import ACTION_NAMES
    assert set(REQUIRED_ACTIONS) <= set(ACTION_NAMES)


def test_the_script_and_styles_are_linked_not_inlined(root):
    """This editor is walked page to page, and inlined they would be sent every time."""
    html = client(root).get("/lines/?ref=1-048").text
    assert '<script src="/static/js/lines.js"></script>' in html
    assert "/static/css/editor.css" in html
    assert "<style>" not in html


def test_the_mount_prefix_reaches_the_client(root):
    """`lines.js` is a static file and cannot hold the prefix; a bare '/save' would post to
    whichever editor owned the root."""
    html = client(root).get("/lines/?ref=1-048").text
    assert '"base": "/lines"' in html or '"base":"/lines"' in html


def test_the_generated_layer_css_carries_a_validator(root):
    """Derived from `config/lines.json`, so the ETag is keyed on the config's contents."""
    c = client(root)
    r = c.get("/lines/layers.css")
    assert r.status_code == 200 and "ly-zone" in r.text
    etag = r.headers["etag"]
    assert c.get("/lines/layers.css",
                 headers={"If-None-Match": etag}).status_code == 304


# --- the walk is measured, never saved -------------------------------------

def test_a_rows_counts_are_measured_not_remembered(root):
    """Why this editor has no `.lst`: every page worked after a saved work-list is written
    makes it wrong."""
    from harness.lines_ui import page_row
    _zones(root)
    before = page_row("1-048", root, "gt/ocr")
    assert before["corrections"] == 0

    _save(root, [IN_ZONE])
    after = page_row("1-048", root, "gt/ocr")
    assert after["corrections"] == 1
    assert after["live"] <= before["live"], "a correction did not settle its band"


def test_the_list_draws_unknown_rather_than_blank(root):
    """`?` until a row is fetched: a blank would read as none."""
    html = client(root, walk=["1-048", "1-049"]).get("/lines/list?ref=1-048").text
    assert html.count(">?</td>") == 6      # three unknown columns per row
    assert "1-049" in html
    assert "measure" in html         # and it says the cost is on request


# --- an empty payload is not an instruction ----------------------------------
#
# A stray `{"ref": …, "lines": []}` must not delete a page's hand-drawn boxes: the store
# has to tell a withdrawal from an accident, and the route an absent key from an empty
# one.


def test_emptying_the_page_is_refused_unless_it_is_stated(root):
    """The refusal says how much it would have destroyed."""
    _zones(root)
    _save(root, [IN_ZONE])
    with pytest.raises(ValueError) as e:
        _save(root, [])
    assert "refusing to delete 1 correction" in str(e.value)
    assert len(corr.load_lines("1-048", root)) == 1


def test_a_stated_withdrawal_goes_through(root):
    _zones(root)
    _save(root, [IN_ZONE])
    res = _save(root, [], withdraw=True)
    assert res["removed"] is True
    assert corr.load_lines("1-048", root) == []


def test_an_absent_ink_exempt_key_leaves_the_rulings_standing(root):
    """`set_ink_exempt` rewrites the file with no `.prev` and no journal, so rulings
    cleared by an absent key could not be recovered."""
    _zones(root)
    _save(root, [IN_ZONE], ink=[{"y0": 700, "y1": 740, "note": "printed rule"}])
    assert corr.load_ink_exempt(root).get("1-048")

    _save_bare(root, {"lines": [IN_ZONE]})          # no ink_exempt key at all
    assert corr.load_ink_exempt(root).get("1-048")


def test_an_explicit_empty_ink_exempt_still_clears(root):
    """No flag needed, unlike the boxes: an exemption can be made again."""
    _zones(root)
    _save(root, [IN_ZONE], ink=[{"y0": 700, "y1": 740, "note": "printed rule"}])
    _save_bare(root, {"lines": [IN_ZONE], "ink_exempt": []})
    assert not corr.load_ink_exempt(root).get("1-048")


def test_a_refused_ruling_leaves_the_corrections_unwritten(root):
    """One save writes two files, and a ruling with no reason is refused."""
    _zones(root)
    with pytest.raises(ValueError):
        _save(root, [IN_ZONE], ink=[{"y0": 700, "y1": 740, "note": ""}])
    assert corr.load_lines("1-048", root) == []
