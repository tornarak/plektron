"""Two zone stores, and what each is allowed to answer.

`gt/zones/` is what a human has been through; `mz/zones/` is what the segmenter
emitted. There is no view over the pair: every reader names one of the two.
"""

from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path

import pytest
from conftest import chukchi_zone_config, write_scan

from harness import zones as zn
from harness import zones_config as zc
from harness import zones_ui as ui


def _render(name, ctx):
    from harness.web import templates

    return templates.get_template(name).render(**ctx, request=None)


def render_html(*a, **kw):
    """The editor page, through the template the server uses."""
    return _render("zones/page.html", ui.page_context(*a, **kw))


def render_list_html(*a, **kw):
    return _render("zones/list.html", ui.list_context(*a, **kw))


JS = "".join((Path(__file__).parent.parent / "web" / "static" / "js" / f"{n}.js")
             .read_text(encoding="utf-8") for n in ("boxes", "zones"))

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"

# The shipped config: `min_zone_h_px` is what separates a zone from a sliver.
CFG = zc.load_config(PROJECT)

ALTO = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Tags><OtherTag ID="BT1" LABEL="{label}"/></Tags>
  <Layout><Page WIDTH="2824" HEIGHT="3897"><PrintSpace>
    <TextBlock ID="{bid}" HPOS="{x0}" VPOS="{y0}" WIDTH="{w}" HEIGHT="{h}"
               TAGREFS="BT1">
      <Shape><Polygon POINTS="{x0} {y0} {x1} {y0} {x1} {y1} {x0} {y1}"/></Shape>
    </TextBlock>
  </PrintSpace></Page></Layout>
</alto>
"""


def write_page(
    root: Path,
    ref: str,
    store: str,
    label="MainZone-P",
    bid="mz_x",
    x0=700,
    y0=600,
    x1=2478,
    y1=900,
):
    d = root / store
    d.mkdir(parents=True, exist_ok=True)
    (d / f"chukchi-{ref}.xml").write_text(
        ALTO.format(
            label=label, bid=bid, x0=x0, y0=y0, x1=x1, y1=y1, w=x1 - x0, h=y1 - y0
        ),
        encoding="utf-8",
    )


def make_scan(root: Path, ref: str):
    write_scan(root, ref,
               ink=tuple((739, y, 2489, y + 32) for y in range(600, 3300, 60)))


# ------------------------------------------------------- the store parameter


def test_each_store_answers_for_itself(tmp_path):
    write_page(tmp_path, "1-048", zn.ZONEDIR, label="MainZone-P")
    write_page(tmp_path, "1-048", zn.MZDIR, label="RunningTitleZone")
    assert zn.read_zones("1-048", tmp_path)[0]["label"] == "MainZone-P"
    assert (
        zn.read_zones("1-048", tmp_path, store=zn.MZDIR)[0]["label"]
        == "RunningTitleZone"
    )
    assert zn.zone_refs(tmp_path) == ["1-048"]
    assert zn.zone_refs(tmp_path, zn.MZDIR) == ["1-048"]


def test_the_default_is_the_human_store(tmp_path):
    """The sidecar readers reach the store through a bare `zone_dir(root)`."""
    write_page(tmp_path, "1-048", zn.MZDIR)
    assert zn.zone_refs(tmp_path) == []
    assert zn.has_zones("1-048", tmp_path) is False
    assert zn.zone_dir(tmp_path) == tmp_path / "gt/zones"


def test_a_prediction_does_not_make_a_page_look_keyed(tmp_path):
    """The editor's resume and its unkeyed counts read `has_zones` on the default
    store."""
    write_page(tmp_path, "1-048", zn.MZDIR)
    assert zn.has_zones("1-048", tmp_path) is False
    assert zn.has_zones("1-048", tmp_path, zn.MZDIR) is True


def test_zone_refs_dedupes_by_real_path(tmp_path):
    """The store parameter is a free path, so it can be a directory of links."""
    import os

    write_page(tmp_path, "1-048", zn.ZONEDIR)
    farm = tmp_path / "somewhere"
    farm.mkdir(parents=True)
    for name in ("chukchi-1-048.xml", "chukchi-1-049.xml"):
        (farm / name).symlink_to(
            os.path.relpath(
                (tmp_path / zn.ZONEDIR / "chukchi-1-048.xml").resolve(), farm.resolve()
            )
        )
    # Two names, one inode: one ref, not two.
    assert zn.zone_refs(tmp_path, "somewhere") == ["1-048"]


def test_a_broken_link_is_skipped_not_raised(tmp_path):
    farm = tmp_path / "somewhere"
    farm.mkdir(parents=True)
    (farm / "chukchi-1-048.xml").symlink_to("../gt/zones/gone.xml")
    assert zn.zone_refs(tmp_path, "somewhere") == []


# --------------------------------------------------------------- the sidecars


def test_the_sidecars_take_no_store(tmp_path):
    """They record human judgements about pages, which no machine store has."""
    import inspect

    for fn in (
        zn.load_splits,
        zn.set_split,
        zn.load_exempt,
        zn.set_exempt,
        zn.load_ink_exempt,
        zn.set_ink_exempt,
        zn.ink_stamp,
        zn.load_ink_cache,
        zn.cached_ink,
        zn.record_ink,
        zn.save_zones,
    ):
        assert "store" not in inspect.signature(fn).parameters, fn.__name__


def test_a_split_marked_once_is_read_by_both_stores(tmp_path):
    """An exemption is a ruling about the page, whoever's zones are measured."""
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    write_page(tmp_path, "1-048", zn.MZDIR)
    zn.set_split("1-048", "plate", tmp_path)
    make_scan(tmp_path, "1-048")
    cfg = zc.load_config(PROJECT)
    for store in (zn.ZONEDIR, zn.MZDIR):
        assert (
            zn.validate_page("1-048", tmp_path, cfg, ink=False, store=store)["split"]
            == "plate"
        )


# ------------------------------------------------------------- the ink cache


def test_a_machine_sweep_never_writes_the_ink_cache(tmp_path):
    """The cache is keyed by ref alone and feeds the editor's page list, which lists
    ground truth."""
    write_page(tmp_path, "1-048", zn.MZDIR)
    make_scan(tmp_path, "1-048")
    cfg = zc.load_config(PROJECT)
    zn.validate_corpus(tmp_path, cfg, ink=True, store=zn.MZDIR)
    assert not (tmp_path / zn.ZONEDIR / zn.INK_CACHE_JSON).exists()
    assert zn.load_ink_cache(tmp_path) == {}


def test_a_human_sweep_still_writes_it(tmp_path):
    """Otherwise the test above would pass on a cache that never works."""
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    make_scan(tmp_path, "1-048")
    zn.validate_corpus(tmp_path, zc.load_config(PROJECT), ink=True)
    assert zn.cached_ink("1-048", tmp_path) is not None


# ---------------------------------------------------------------- the predictor


def test_predict_refuses_a_page_with_no_blot(tmp_path):
    """The model was trained on blotted rasters; `assemble` refuses the plain scan
    too."""
    make_scan(tmp_path, "1-048")
    with pytest.raises(FileNotFoundError, match="blotted"):
        zn.predict("1-048", tmp_path, net=object(), sha="x")


def test_predict_all_skips_exempt_pages(tmp_path):
    """A plate has no right answer. Skipped pages are counted, not dropped."""
    (tmp_path / zn.BLOTDIR).mkdir(parents=True)
    zn.set_split("1-048", "plate", tmp_path)

    called = []

    def fake_predict(ref, root, **kw):
        called.append(ref)
        return {"ref": ref, "zones": 0}

    import harness.zones as mod

    real_predict, real_load = mod.predict, mod.load_segmenter
    mod.predict = fake_predict
    mod.load_segmenter = lambda *a, **k: (object(), "sha")
    try:
        rep = mod.predict_all(tmp_path, refs=["1-048", "1-102"])
    finally:
        mod.predict, mod.load_segmenter = real_predict, real_load

    assert called == []  # neither: 1-102 has no blot either
    assert rep["exempt_skipped"] == 1
    assert rep["skipped_no_blot"] == "1-102"


# ----------------------------------------------------------------- the editor


def test_a_page_with_no_ground_truth_opens_on_the_prediction(tmp_path):
    """Its bands are snapped to the configured column: the model was never shown that
    the measure is fixed. A *stored* zone matching no column is a finding, and kept."""

    write_page(tmp_path, "1-102", zn.MZDIR, x0=812, y0=700, x1=2301, y1=980)
    make_scan(tmp_path, "1-102")
    st = ui.page_state("1-102", tmp_path, zc.load_config(PROJECT))
    assert st["keyed"] is False and st["proposal"] == "mz"
    z = st["zones"][0]
    assert (z["y0"], z["y1"]) == (700, 980)  # y is the model's
    assert (z["x0"], z["x1"]) == (
        st["columns"][0]["x0"],
        st["columns"][0]["x1"],
    )  # x is the page's


def test_ground_truth_wins_in_the_editor_too(tmp_path):
    """With no store asked for: `gt` where the page is keyed, `mz` otherwise, reported
    as the real store shown with `pinned: False`."""

    write_page(tmp_path, "1-048", zn.ZONEDIR, label="MainZone-P")
    write_page(tmp_path, "1-048", zn.MZDIR, label="RunningTitleZone")
    make_scan(tmp_path, "1-048")
    st = ui.page_state("1-048", tmp_path, zc.load_config(PROJECT))
    assert st["proposal"] == "" and st["zones"][0]["label"] == "MainZone-P"
    assert (st["store"], st["shown"], st["pinned"]) == ("gt", "gt", False)
    pinned = ui.page_state("1-048", tmp_path, zc.load_config(PROJECT), store="mz")
    assert (pinned["store"], pinned["shown"], pinned["pinned"]) == ("mz", "mz", True)


def test_the_selector_shows_each_store_on_a_page_that_has_both(tmp_path):
    cfg = zc.load_config(PROJECT)
    write_page(tmp_path, "1-048", zn.ZONEDIR, label="MainZone-P", y0=600, y1=900)
    write_page(tmp_path, "1-048", zn.MZDIR, label="RunningTitleZone", y0=610, y1=880)
    make_scan(tmp_path, "1-048")
    seen = {s: ui.page_state("1-048", tmp_path, cfg, store=s) for s in ui.STORES}
    assert set(seen) == {"gt", "mz", "llm", "paras"}
    assert seen["gt"]["shown"] == "gt"
    assert seen["mz"]["shown"] == "mz"
    assert seen["gt"]["zones"][0]["label"] == "MainZone-P"
    assert seen["mz"]["zones"][0]["label"] == "RunningTitleZone"
    assert seen["mz"]["proposal"] == "mz" and seen["gt"]["proposal"] == ""
    # Presence is reported whichever store is selected.
    for st in seen.values():
        assert st["present"] == {"gt": 1, "mz": 1}
        assert "view" not in st


def test_an_empty_store_is_an_answer_not_an_error(tmp_path):
    """Pinning a store the page is not in shows nothing, and never falls back to the
    other one."""

    cfg = zc.load_config(PROJECT)
    write_page(tmp_path, "1-102", zn.MZDIR)
    make_scan(tmp_path, "1-102")
    gt = ui.page_state("1-102", tmp_path, cfg, store="gt")
    assert gt["shown"] == "" and gt["zones"] == [] and gt["present"]["gt"] is None
    assert gt["present"]["mz"] == 1  # still says where to look
    assert ui.page_state("1-102", tmp_path, cfg, store="mz")["shown"] == "mz"


def test_an_unknown_store_is_refused(tmp_path):
    
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    make_scan(tmp_path, "1-048")
    with pytest.raises(ValueError, match="store must be one of"):
        ui.page_state("1-048", tmp_path, zc.load_config(PROJECT), store="gt/zones")


def test_the_selector_is_orthogonal_to_the_itinerary(tmp_path):
    """Neighbours do not change when the store does."""

    cfg = zc.load_config(PROJECT)
    for r in ("1-048", "1-102", "1-103"):
        write_page(tmp_path, r, zn.MZDIR)
        make_scan(tmp_path, r)
    write_page(tmp_path, "1-102", zn.ZONEDIR)
    itin = ["1-048", "1-102", "1-103"]
    nav = {
        s: ui.page_state("1-102", tmp_path, cfg, itinerary=itin, store=s)
        for s in ui.STORES
    }
    for st in nav.values():
        assert (st["prev"], st["next"], st["index"], st["total"]) == (
            "1-048",
            "1-103",
            2,
            3,
        )


def test_an_undeclared_label_is_dropped_and_named(tmp_path):
    """Mapping it to something plausible would hide a model trained against a
    different class map."""

    write_page(tmp_path, "1-102", zn.MZDIR, label="NoSuchZone")
    make_scan(tmp_path, "1-102")
    st = ui.page_state("1-102", tmp_path, zc.load_config(PROJECT))
    assert st["zones"] == [] and st["proposal_dropped"] == ["NoSuchZone"]


def test_the_banner_marks_a_proposal_and_only_a_proposal(tmp_path):
    cfg = zc.load_config(PROJECT)
    write_page(tmp_path, "1-102", zn.MZDIR)
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    make_scan(tmp_path, "1-102")
    make_scan(tmp_path, "1-048")
    assert "id='proposal'" in render_html("1-102", tmp_path, cfg)
    assert "id='proposal'" not in render_html("1-048", tmp_path, cfg)


def test_the_page_list_separates_predicted_from_untouched(tmp_path):
    import re

    
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    write_page(tmp_path, "1-102", zn.MZDIR)
    for r in ("1-048", "1-102", "1-103"):
        make_scan(tmp_path, r)
    html = render_list_html(
        tmp_path, zc.load_config(PROJECT), itinerary=["1-048", "1-102", "1-103"]
    )
    states = {
        ref: re.search(
            rf'href="[^"]*\?ref={ref}".*?class="dot s-(\w+)"', html, re.S
        ).group(1)
        for ref in ("1-048", "1-102", "1-103")
    }
    assert states == {"1-048": "ok", "1-102": "proposed", "1-103": "todo"}


def test_the_page_list_counts_both_stores_per_page(tmp_path):
    """`proposed` names only a page with no ground truth, so a prediction beside keyed
    work needs its own column."""
    import re

    
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    write_page(tmp_path, "1-048", zn.MZDIR)
    write_page(tmp_path, "1-102", zn.MZDIR)
    for r in ("1-048", "1-102", "1-103"):
        make_scan(tmp_path, r)
    html = render_list_html(
        tmp_path, zc.load_config(PROJECT), itinerary=["1-048", "1-102", "1-103"]
    )
    cells = {
        ref: re.search(
            rf'href="[^"]*\?ref={ref}".*?'
            rf"<td class='num'>(\d*)</td>\s*<td class='num dim mz'>(\d*)</td>",
            html,
            re.S,
        ).groups()
        for ref in ("1-048", "1-102", "1-103")
    }
    # gt keyed and predicted; predicted only; neither.
    assert cells["1-048"][0] and cells["1-048"][1]
    assert cells["1-102"] == ("", cells["1-048"][1])
    assert cells["1-103"] == ("", "")


def test_the_list_can_widen_to_every_scan(tmp_path):
    """The default list shows only pages some store holds."""

    write_page(tmp_path, "1-048", zn.ZONEDIR)
    for r in ("1-048", "1-102", "1-103"):
        make_scan(tmp_path, r)
    cfg = zc.load_config(PROJECT)
    assert render_list_html(tmp_path, cfg).count("<tr ") == 1
    assert render_list_html(tmp_path, cfg, scope="all").count("<tr ") == 3


# ------------------------------------------------------- what a sweep leaves alone


def test_a_page_with_a_prediction_is_left_alone_unless_forced(tmp_path):
    """The mz file's model sha is the only witness to which model wrote it."""
    make_scan(tmp_path, "1-048")
    write_page(tmp_path, "1-048", zn.MZDIR)
    zn.blot_dir(tmp_path).mkdir(parents=True, exist_ok=True)
    (zn.blot_dir(tmp_path) / "chukchi-1-048.png").write_bytes(b"")
    assert zn.predict_skip("1-048", tmp_path) == "already predicted"
    assert zn.predict_skip("1-048", tmp_path, force=True) == ""


def test_an_exempt_page_is_refused_even_under_force(tmp_path):
    """`force` means "replace what is there"; only naming the page (`single`) overrides
    an exemption."""
    make_scan(tmp_path, "1-001")
    zn.blot_dir(tmp_path).mkdir(parents=True, exist_ok=True)
    (zn.blot_dir(tmp_path) / "chukchi-1-001.png").write_bytes(b"")
    zn.save_zones("1-001", [], tmp_path, split="plate")
    assert zn.predict_skip("1-001", tmp_path) == "ruled not a text page"
    assert zn.predict_skip("1-001", tmp_path, force=True) == "ruled not a text page"
    assert zn.predict_skip("1-001", tmp_path, single=True) == ""


def test_a_sweep_reports_what_it_skipped_rather_than_omitting_it(tmp_path):
    make_scan(tmp_path, "1-048")
    write_page(tmp_path, "1-048", zn.MZDIR)
    assert zn.predict_skip("1-048", tmp_path) == "already predicted"
    assert zn.predict_skip("1-048", tmp_path, force=True) == "no blotted raster"


# ----------------------------------------------------------------- the scoring


def frozen_split(root: Path, train: list[str], evl: list[str]):
    d = root / zn.DATADIR
    d.mkdir(parents=True, exist_ok=True)
    for name, refs in (("train", train), ("eval", evl)):
        (d / f"{name}.lst").write_text(
            "".join(f"{zn.DATADIR}/chukchi-{r}.xml\n" for r in refs), encoding="utf-8"
        )


def multi_page(root: Path, ref: str, store: str, zones: list[tuple[str, int, int]]):
    """A page with several zones, so a confusion matrix has something to count."""
    blocks, tags, seen = [], [], {}
    for i, (label, y0, y1) in enumerate(zones):
        if label not in seen:
            seen[label] = f"BT{len(seen) + 1}"
            tags.append(f'<OtherTag ID="{seen[label]}" LABEL="{label}"/>')
        blocks.append(
            f'<TextBlock ID="b{i}" HPOS="700" VPOS="{y0}" WIDTH="1778" '
            f'HEIGHT="{y1 - y0}" TAGREFS="{seen[label]}">'
            f'<Shape><Polygon POINTS="700 {y0} 2478 {y0} 2478 {y1} 700 {y1}"/>'
            f"</Shape></TextBlock>"
        )
    d = root / store
    d.mkdir(parents=True, exist_ok=True)
    (d / f"chukchi-{ref}.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">'
        f'<Tags>{"".join(tags)}</Tags><Layout>'
        f'<Page WIDTH="2824" HEIGHT="3897"><PrintSpace>{"".join(blocks)}'
        "</PrintSpace></Page></Layout></alto>",
        encoding="utf-8",
    )


PERM = {
    "MainZone-P": "MarginTextZone-Notes",
    "MarginTextZone-Notes": "RunningTitleZone",
    "RunningTitleZone": "MainZone-P",
}


def permuted_corpus(tmp_path: Path, refs: list[str]):
    """Ground truth, and a prediction of it with the labels consistently rotated."""
    truth = [
        ("RunningTitleZone", 600, 700),
        ("MainZone-P", 720, 1500),
        ("MarginTextZone-Notes", 1550, 2000),
    ]
    for r in refs:
        multi_page(tmp_path, r, zn.ZONEDIR, truth)
        multi_page(
            tmp_path, r, zn.MZDIR, [(PERM[lbl], y0, y1) for lbl, y0, y1 in truth]
        )


def test_score_refuses_without_the_frozen_split(tmp_path):
    """The live lists move as pages are keyed, so they cannot say which pages the
    model was trained on."""
    permuted_corpus(tmp_path, ["1-048"])
    with pytest.raises(FileNotFoundError, match="no split for this model"):
        zn.score(tmp_path, CFG)


def test_score_never_blends_the_splits(tmp_path):
    permuted_corpus(tmp_path, ["1-048", "1-052", "1-053"])
    frozen_split(tmp_path, ["1-048", "1-052"], ["1-053"])
    rep = zn.score(tmp_path, CFG)
    by = {(r["split"], r["counting"]): r for r in rep["splits"]}
    assert by[("trained-on", "as emitted")]["pages"] == 2
    assert by[("eval", "as emitted")]["pages"] == 1
    # Consistently permuted, so nothing agrees, slivers counted or not.
    for counting in ("as emitted", f">={CFG['min_zone_h_px']}px"):
        assert by[("trained-on", counting)]["recall"] == 0.0
        assert by[("eval", counting)]["recall"] == 0.0


def test_pages_only_agents_zoned_are_scored_when_asked_for(tmp_path):
    truth = [("RunningTitleZone", 600, 700), ("MainZone-P", 720, 1500)]
    for ref in ("1-048", "1-052"):
        multi_page(tmp_path, ref, zn.MZDIR, truth)
        multi_page(tmp_path, ref, zn.AGENTS, truth)
    frozen_split(tmp_path, ["1-048"], ["1-052"])
    assert zn.score(tmp_path, CFG)["pages_compared"] == 0
    rep = zn.score(tmp_path, CFG, unreviewed=True)
    by = {(r["split"], r["counting"]): r for r in rep["splits"]}
    assert rep["pages_compared"] == 2 and rep["unreviewed"] == 2
    assert by[("eval", "as emitted")]["recall"] == 100.0
    assert rep["permutation"]["holds_out"] == 100.0


def test_an_exempt_page_is_not_scored(tmp_path):
    """It has no correct segmentation, so every region drawn there would count as
    spurious and pull precision down."""
    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 600, 900)])
    multi_page(tmp_path, "1-048", zn.MZDIR, [("MainZone-P", 600, 900)])
    # A plate, covered in guesses.
    multi_page(tmp_path, "1-083", zn.ZONEDIR, [])
    multi_page(
        tmp_path,
        "1-083",
        zn.MZDIR,
        [("MainZone-P", 100 * i, 100 * i + 80) for i in range(1, 9)],
    )
    zn.set_split("1-083", "plate", tmp_path)
    frozen_split(tmp_path, ["1-048"], [])
    rep = zn.score(tmp_path, CFG)
    assert rep["exempt_skipped"] == "1-083"
    assert rep["pages_compared"] == 1
    by = {(r["split"], r["counting"]): r for r in rep["splits"]}
    row = by[("trained-on", f">={CFG['min_zone_h_px']}px")]
    assert row["spurious"] == 0 and row["precision"] == 100.0


def test_score_reports_both_directions(tmp_path):
    """`recall` cannot see over-segmentation; `precision` can. Each is reported with
    the slivers in and out."""
    truth = [("RunningTitleZone", 600, 700), ("MainZone-P", 720, 1500)]
    multi_page(tmp_path, "1-048", zn.ZONEDIR, truth)
    multi_page(
        tmp_path,
        "1-048",
        zn.MZDIR,
        truth
        + [
            ("QuireMarksZone", 2000, 2007),  # a 7 px sliver
            ("QuireMarksZone", 2100, 2105),
        ],
    )  # and another
    frozen_split(tmp_path, ["1-048"], [])
    by = {(r["split"], r["counting"]): r for r in zn.score(tmp_path, CFG)["splits"]}
    raw = by[("trained-on", "as emitted")]
    kept = by[("trained-on", f">={CFG['min_zone_h_px']}px")]
    assert raw["recall"] == 100.0 and kept["recall"] == 100.0
    assert raw["pred_zones"] == 4 and kept["pred_zones"] == 2
    assert raw["precision"] == 50.0 and kept["precision"] == 100.0
    assert raw["spurious"] == 2 and kept["spurious"] == 0


def test_the_permutation_test_separates_relabelling_from_a_weak_model(tmp_path):
    """A 1-1 label map that holds on held-out pages means the geometry was learned and
    only the names are wrong."""
    permuted_corpus(tmp_path, ["1-048", "1-052", "1-053"])
    frozen_split(tmp_path, ["1-048", "1-052"], ["1-053"])
    p = zn.score(tmp_path, CFG)["permutation"]
    assert p["bijective"] is True
    assert p["holds_out"] == 100.0  # derived on train, perfect on eval
    assert "MainZone-P->MarginTextZone-Notes" in p["map"]


def test_a_correct_model_is_not_reported_as_a_relabelling(tmp_path):
    """The identity is a bijection that holds out perfectly, so `bijective` alone
    cannot mean "shuffled"."""
    truth = [("RunningTitleZone", 600, 700), ("MainZone-P", 720, 1500)]
    for r in ("1-048", "1-052"):
        multi_page(tmp_path, r, zn.ZONEDIR, truth)
        multi_page(tmp_path, r, zn.MZDIR, truth)
    frozen_split(tmp_path, ["1-048"], ["1-052"])
    p = zn.score(tmp_path, CFG)["permutation"]
    assert p["bijective"] is True and p["holds_out"] == 100.0
    assert p["is_identity"] is True
    with pytest.raises(ValueError, match="identity"):
        zn.remap_model(tmp_path, zn.DEFAULT_MODEL, commit=False, cfg=CFG)


def test_a_diffuse_error_is_not_reported_as_a_permutation(tmp_path):
    """Otherwise `--remap-model` would rename channels on noise."""
    multi_page(
        tmp_path,
        "1-048",
        zn.ZONEDIR,
        [("MainZone-P", 600, 700), ("MainZone-P", 720, 900)],
    )
    multi_page(
        tmp_path,
        "1-048",
        zn.MZDIR,
        [("RunningTitleZone", 600, 700), ("MainZone-Other", 720, 900)],
    )
    multi_page(tmp_path, "1-052", zn.ZONEDIR, [("MainZone-P", 600, 700)])
    multi_page(tmp_path, "1-052", zn.MZDIR, [("QuireMarksZone", 600, 700)])
    frozen_split(tmp_path, ["1-048"], ["1-052"])
    p = zn.score(tmp_path, CFG)["permutation"]
    # One truth label, three different predictions: the map cannot hold out.
    assert p["holds_out"] < zn.MIN_HOLDOUT


def test_remap_refuses_when_the_evidence_is_thin(tmp_path):
    """A map that is not a bijection must not reach the weights."""
    multi_page(
        tmp_path,
        "1-048",
        zn.ZONEDIR,
        [("MainZone-P", 600, 700), ("RunningTitleZone", 720, 900)],
    )
    multi_page(
        tmp_path,
        "1-048",
        zn.MZDIR,
        [("MainZone-Other", 600, 700), ("MainZone-Other", 720, 900)],
    )
    frozen_split(tmp_path, ["1-048"], [])
    with pytest.raises(ValueError, match="refusing to rewrite"):
        zn.remap_model(tmp_path, zn.DEFAULT_MODEL, commit=False, cfg=CFG)


def test_remap_measures_the_checkpoint_it_is_given(tmp_path, monkeypatch):
    """`mz/zones/` holds the installed model's work: agreeing with the truth there, it had a
    shuffled checkpoint refused as sound."""
    truth = [("RunningTitleZone", 600, 700), ("MainZone-P", 720, 1500)]
    for r in ("1-048", "1-052"):
        multi_page(tmp_path, r, zn.ZONEDIR, truth)
        multi_page(tmp_path, r, zn.MZDIR, truth)
    frozen_split(tmp_path, ["1-048"], ["1-052"])
    seen = []

    def predicted(refs, root, cfg, model_path, *a, **k):
        seen.append(model_path)
        return {r: zn.read_zones(r, root, store=zn.MZDIR) for r in refs}

    monkeypatch.setattr(zn, "predicted_zones", predicted)
    for model, measured in ((zn.DEFAULT_MODEL, None), ("run/best.safetensors",) * 2):
        with pytest.raises(ValueError, match="identity"):
            zn.remap_model(tmp_path, model, cfg=CFG)
        assert seen.pop() == measured


# ------------------------------------------------------------ un-keying a page


def test_a_page_keyed_then_emptied_can_only_be_withdrawn(tmp_path):
    """`save_zones` refuses an empty save: "keyed and holds nothing" and "exempt" each
    mean something else."""
    make_scan(tmp_path, "1-048")
    zn.save_zones(
        "1-048",
        [{"label": "MainZone-P", "x0": 700, "y0": 600, "x1": 2478, "y1": 900}],
        tmp_path,
    )
    assert zn.has_zones("1-048", tmp_path)
    with pytest.raises(ValueError, match="delete"):
        zn.save_zones("1-048", [], tmp_path)  # and the refusal names the way out
    rep = zn.delete_zones("1-048", tmp_path, commit=True)
    assert rep["zones"] == 1 and not zn.has_zones("1-048", tmp_path)


@pytest.mark.parametrize("mark, after", [("eval", "eval"), ("train", None)])
def test_a_page_held_out_stays_held_out_when_it_is_deleted(tmp_path, mark, after):
    """1-154 was held out when the installed model was scored, deleted, and keyed again: it
    came back as a page to train on."""
    make_scan(tmp_path, "1-048")
    zones = [{"label": "MainZone-P", "x0": 700, "y0": 600, "x1": 2478, "y1": 900}]
    zn.save_zones("1-048", zones, tmp_path, split=mark)
    got = zn.delete_zones("1-048", tmp_path, commit=True)
    assert zn.load_splits(tmp_path).get("1-048") == after
    assert got["kept"] == (after or "")
    zn.save_zones("1-048", zones, tmp_path)
    assert zn.load_splits(tmp_path)["1-048"] == mark


def test_deleting_takes_the_exemptions_with_it(tmp_path):
    make_scan(tmp_path, "1-048")
    zn.save_zones(
        "1-048",
        [{"label": "MainZone-P", "x0": 700, "y0": 600, "x1": 2478, "y1": 900}],
        tmp_path,
        split="eval",
    )
    zn.set_exempt("1-048", ["title-first"], tmp_path)
    zn.set_ink_exempt("1-048", [{"y0": 10, "y1": 20, "note": "smudge"}], tmp_path)
    zn.delete_zones("1-048", tmp_path, commit=True)
    assert zn.load_exempt(tmp_path).get("1-048") in (None, [])
    assert zn.load_ink_exempt(tmp_path).get("1-048") in (None, [])


def test_deleting_is_previewed_journalled_and_recoverable(tmp_path):
    """`.prev` is one deep, the journal permanent, `commit` required."""
    make_scan(tmp_path, "1-048")
    zn.save_zones(
        "1-048",
        [{"label": "MainZone-P", "x0": 700, "y0": 600, "x1": 2478, "y1": 900}],
        tmp_path,
    )
    assert zn.delete_zones("1-048", tmp_path)["committed"] is False
    assert zn.has_zones("1-048", tmp_path)  # preview wrote nothing
    zn.delete_zones("1-048", tmp_path, commit=True)
    assert (tmp_path / zn.ZONEDIR / "chukchi-1-048.xml.prev").exists()
    log = (tmp_path / zn.ZONEDIR / zn.JOURNAL).read_text(encoding="utf-8")
    assert '"deleted_at"' in log and '"ref": "1-048"' in log
    assert zn.delete_zones("1-048", tmp_path, commit=True)["exists"] is False


# --------------------------------------------------------- paragraph splitting


def ruled_page(root: Path, ref: str, lines, w=2824, h=3897):
    """A raster of black bars standing in for lines of type.

    `lines` is `(y, indent, width)`, the indent relative to the column at x=700.
    """
    from PIL import Image, ImageDraw

    d = root / "scans"
    d.mkdir(parents=True, exist_ok=True)
    im = Image.new("L", (w, h), 255)
    dr = ImageDraw.Draw(im)
    for y, ind, wid in lines:
        dr.rectangle([700 + ind, y, 700 + ind + wid, y + 40], fill=0)
    im.save(d / f"chukchi-{ref}.png")


def test_an_indented_line_inside_a_zone_is_a_paragraph_start(tmp_path):
    """The segmenter cannot find these: two abutting MainZone-P rectangles rasterize to
    one target."""
    ruled_page(
        tmp_path,
        "1-048",
        [
            (600, 120, 1600),  # the zone's own first line — never reported
            (700, 15, 1600),  # continuing
            (800, 122, 1600),  # a new paragraph
            (900, 15, 1600),
        ],
    )
    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 580, 1000)])
    hits = zn.paragraph_starts("1-048", tmp_path, CFG)
    assert len(hits) == 1
    assert hits[0]["zone"] == 1 and hits[0]["index"] == 3  # both 1-based
    # `indent` is against the margin the page's body sets, not the column edge: a line
    # 122 px in, over body lines at 15 px, reads ~107.
    assert hits[0]["y"] == 800
    assert 100 <= hits[0]["indent"] <= 115


def test_a_speck_in_the_margin_is_not_a_line(tmp_path):
    """A run narrower than `min_line_w_px` is dirt."""
    ruled_page(tmp_path, "1-048", [(600, 120, 1600), (700, 15, 1600), (800, 1400, 12)])
    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 580, 900)])
    assert zn.paragraph_starts("1-048", tmp_path, CFG) == []


def test_a_fleck_beside_a_line_does_not_set_the_page_margin(tmp_path):
    """`min_line_w_px` cannot reach a fleck that shares its rows with a line of type.
    `1-160` is the page: prose beside a figure, flecks down the gutter. Taken as the
    margin they make every clean line look indented."""
    lines = [(600 + 60 * i, 15, 1600) for i in range(12)]
    lines.append((1320, 120, 1600))            # the one true opening
    lines += [(660, -50, 6), (900, -55, 8), (1080, -45, 5)]   # flecks in the gutter
    ruled_page(tmp_path, "1-048", lines)
    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 580, 1400)])
    hits = zn.paragraph_starts("1-048", tmp_path, CFG)
    assert [h["y"] for h in hits] == [1320]


def test_a_short_last_line_still_attests_the_margin(tmp_path):
    """Do not restrict the margin to lines that fill the measure: a paragraph's last
    line is short but flush left, and doing so loses real boundaries."""
    lines = [(600, 120, 1600), (660, 15, 1600), (720, 15, 300), (780, 15, 260)]
    ruled_page(tmp_path, "1-048", lines)
    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 580, 850)])
    assert zn.paragraph_starts("1-048", tmp_path, CFG) == []


def test_a_ruled_start_still_reports_but_does_not_cut(tmp_path):
    """A start ruled "not a paragraph" keeps its row and carries the note."""
    ruled = {"1-048": [{"y0": 780, "y1": 830, "note": "not a paragraph"}]}
    ruled_path = tmp_path / zn.ZONEDIR / zn.PARA_EXEMPT_JSON
    ruled_path.parent.mkdir(parents=True, exist_ok=True)
    ruled_path.write_text(json.dumps(ruled), encoding="utf-8")
    ruled_page(tmp_path, "1-048",
               [(600, 120, 1600), (700, 15, 1600), (800, 122, 1600)])
    zones = [{"label": "MainZone-P", "x0": 700, "x1": 2478, "y0": 580, "y1": 900}]
    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 580, 900)])

    hits = zn.paragraph_starts("1-048", tmp_path, CFG)
    assert [(h["y"], h["exempt"], h["note"]) for h in hits] == [
        (800, True, "not a paragraph")]
    assert zn.split_at_paragraphs(zones, "1-048", tmp_path, CFG) == zones


def test_only_the_configured_labels_are_examined(tmp_path):
    """An indent means something else inside a footnote or a running title."""
    ruled_page(tmp_path, "1-048", [(600, 120, 1600), (700, 15, 1600), (800, 122, 1600)])
    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MarginTextZone-Notes", 580, 900)])
    assert zn.paragraph_starts("1-048", tmp_path, CFG) == []


def test_splitting_cuts_at_the_opening_line(tmp_path):
    ruled_page(tmp_path, "1-048", [(600, 120, 1600), (700, 15, 1600), (800, 122, 1600)])
    zones = [{"label": "MainZone-P", "x0": 700, "x1": 2478, "y0": 580, "y1": 900}]
    out = zn.split_at_paragraphs(zones, "1-048", tmp_path, CFG)
    assert [(z["y0"], z["y1"]) for z in out] == [(580, 800), (800, 900)]
    assert all(z["label"] == "MainZone-P" and z["x0"] == 700 for z in out)


def test_a_split_piece_carries_that_it_opens_a_paragraph(tmp_path):
    """Every piece inherits the zone's label, so the label cannot say which begin a
    paragraph. That matters once `paragraph_split.labels` lists more than
    `MainZone-P`."""
    ruled_page(tmp_path, "1-048", [(600, 120, 1600), (700, 15, 1600), (800, 122, 1600)])
    zones = [{"label": "MainZone-P", "x0": 700, "x1": 2478, "y0": 580, "y1": 900}]
    out = zn.split_at_paragraphs(zones, "1-048", tmp_path, CFG)
    assert [z["paragraph_open"] for z in out] == [False, True]


def test_an_uncut_zone_makes_no_claim_either_way(tmp_path):
    """The key is absent, not False: False would read as "the raster says this is a
    continuation", which it never says."""
    ruled_page(tmp_path, "1-048", [(600, 120, 1600), (700, 15, 1600)])
    zones = [{"label": "MainZone-P", "x0": 700, "x1": 2478, "y0": 580, "y1": 800}]
    assert "paragraph_open" not in zn.split_at_paragraphs(
        zones, "1-048", tmp_path, CFG)[0]


def test_a_sliver_folds_into_a_neighbour_of_the_same_label(tmp_path):
    """A cut at the top of the opening line leaves the whitespace above as its own band.
    `down` gives it to the paragraph below."""
    segs = [[100, 118, "MainZone-P"], [118, 600, "MainZone-P"]]
    assert zn._consolidate(segs, 30, "down") == [[100, 600, "MainZone-P"]]
    segs = [[100, 580, "MainZone-P"], [580, 598, "MainZone-P"]]
    assert zn._consolidate(segs, 30, "up") == [[100, 598, "MainZone-P"]]


def test_a_sliver_never_folds_across_a_label(tmp_path):
    """It would retype a strip of page. Within one zone's split it cannot happen; over
    a decoder's output it can."""
    segs = [[100, 118, "MainZone-P"], [118, 600, "MarginTextZone-Notes"]]
    assert zn._consolidate(segs, 30, "down") == segs
    # The only match is above, so `down` gives way.
    segs = [
        [100, 560, "MainZone-P"],
        [560, 578, "MainZone-P"],
        [578, 900, "MarginTextZone-Notes"],
    ]
    assert zn._consolidate(segs, 30, "down") == [
        [100, 578, "MainZone-P"],
        [578, 900, "MarginTextZone-Notes"],
    ]


def test_a_zone_with_one_paragraph_is_returned_unchanged(tmp_path):
    ruled_page(tmp_path, "1-048", [(600, 120, 1600), (700, 15, 1600)])
    zones = [{"label": "MainZone-P", "x0": 700, "x1": 2478, "y0": 580, "y1": 800}]
    assert zn.split_at_paragraphs(zones, "1-048", tmp_path, CFG) == zones


# ------------------------------------------------------------ the DP decoder


def test_the_decoder_cannot_emit_a_sliver_or_an_overlap(tmp_path):
    """One label per row rules out an overlap; the minimum duration, a sliver."""
    import numpy as np

    n, k = 300, 3
    rows = np.full((n, k), 0.01)
    rows[0:100, 0] = 0.9  # a real band
    rows[100:104, 1] = 0.9  # a 4-row sliver: must not survive
    rows[104:300, 2] = 0.9  # another real band
    rows[50:60, 2] = 0.9  # class 2 also confident inside class 0's band
    segs = zn._segmental_decode(rows, min_len=20)
    labelled = [s for s in segs if s[2] is not None]
    assert all(j - i >= 20 for i, j, _ in labelled)
    # The segments tile the page in order.
    assert segs[0][0] == 0 and segs[-1][1] == n
    for a, b in pairwise(segs):
        assert a[1] == b[0]


def test_the_decoder_merges_a_fragmented_band(tmp_path):
    """Adjacent runs of one label are one band."""
    import numpy as np

    rows = np.full((200, 2), 0.01)
    rows[0:90, 0] = 0.9
    rows[90:95, 0] = 0.55  # a dip in confidence, not a boundary
    rows[95:200, 0] = 0.9
    segs = [s for s in zn._segmental_decode(rows, min_len=10) if s[2] is not None]
    assert len(segs) == 1 and segs[0] == (0, 200, 0)


def test_the_decoder_does_not_enforce_the_order_rules(tmp_path):
    """The book breaks its own order and `rank-monotone` warns of it, which it could not
    if the decoder never emitted such a page."""
    import numpy as np

    rows = np.full((200, 2), 0.01)
    rows[0:100, 1] = 0.9  # class 1 on top...
    rows[100:200, 0] = 0.9  # ...class 0 below, whatever their ranks
    segs = [s for s in zn._segmental_decode(rows, min_len=10) if s[2] is not None]
    assert [s[2] for s in segs] == [1, 0]


# ------------------------------------------------------------ the train merge


def test_a_train_merge_folds_the_training_copy_and_not_the_store(tmp_path):
    """`train_merges` narrows what the segmenter learns; the keyed file keeps the
    distinction a human drew."""
    multi_page(
        tmp_path,
        "1-048",
        zn.ZONEDIR,
        [("MainZone-Quote", 600, 900), ("MainZone-P", 950, 1400)],
    )
    (tmp_path / zn.BLOTDIR).mkdir(parents=True, exist_ok=True)
    (tmp_path / zn.BLOTDIR / "chukchi-1-048.png").write_bytes(b"x")
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    import json

    cfg = chukchi_zone_config()
    (tmp_path / "config/zones.json").write_text(json.dumps(cfg), encoding="utf-8")

    rep = zn.assemble(tmp_path)
    assert rep["merged"] == "MainZone-Quote->MainZone-Other"
    assert rep["merged_pages"] == 1
    assert "MainZone-Quote" not in rep["classes"]

    train = (tmp_path / zn.DATADIR / "chukchi-1-048.xml").read_text(encoding="utf-8")
    assert "MainZone-Quote" not in train and "MainZone-Other" in train
    # A real file: writing through a link would edit the ground truth.
    assert not (tmp_path / zn.DATADIR / "chukchi-1-048.xml").is_symlink()
    assert zn.read_zones("1-048", tmp_path)[0]["label"] == "MainZone-Quote"


def test_a_declared_fold_no_page_carries_still_links(tmp_path):
    """A copy identical to the ground truth could only fall behind it."""
    import json

    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 600, 900)])
    (tmp_path / zn.BLOTDIR).mkdir(parents=True, exist_ok=True)
    (tmp_path / zn.BLOTDIR / "chukchi-1-048.png").write_bytes(b"x")
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    cfg = chukchi_zone_config()
    (tmp_path / "config/zones.json").write_text(json.dumps(cfg), encoding="utf-8")

    rep = zn.assemble(tmp_path)
    assert rep["merged"] == "MainZone-Quote->MainZone-Other"
    assert rep["merged_pages"] == 0
    assert (tmp_path / zn.DATADIR / "chukchi-1-048.xml").is_symlink()


def test_no_merge_declared_keeps_assemble_on_symlinks(tmp_path):
    import json

    multi_page(tmp_path, "1-048", zn.ZONEDIR, [("MainZone-P", 600, 900)])
    (tmp_path / zn.BLOTDIR).mkdir(parents=True, exist_ok=True)
    (tmp_path / zn.BLOTDIR / "chukchi-1-048.png").write_bytes(b"x")
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    cfg = chukchi_zone_config()
    cfg.pop("train_merges", None)
    (tmp_path / "config/zones.json").write_text(json.dumps(cfg), encoding="utf-8")
    rep = zn.assemble(tmp_path)
    assert rep["merged"] == "" and rep["merged_pages"] == 0
    assert (tmp_path / zn.DATADIR / "chukchi-1-048.xml").is_symlink()
    # The training set and lists in `data/`, checkpoints in `model/`, nothing loose.
    assert sorted(p.name for p in (tmp_path / zn.WORKDIR).iterdir()) == [
        "data", "model"]


# --------------------------------------------------------------- the ignores


def test_the_derived_stores_are_ignored_and_gt_is_not():
    """An unanchored `zones/` pattern would also match the tracked `gt/zones/`, and a
    newly keyed page would silently never be added. Only git knows what a pattern
    matches, so ask it."""
    import subprocess

    def ignored(p):
        return (
            subprocess.run(
                ["git", "check-ignore", "-q", p], cwd=PROJECT, capture_output=True
            ).returncode
            == 0
        )

    assert ignored("mz/zones/chukchi-1-048.xml")
    assert not ignored("gt/zones/chukchi-9-999.xml")
    assert not ignored("gt/zones/_train.lst")


def test_predict_refuses_to_write_provenance_it_does_not_have(tmp_path):
    """An empty `sha256` would read as recorded."""
    (tmp_path / zn.BLOTDIR).mkdir(parents=True)
    (tmp_path / zn.BLOTDIR / "chukchi-1-048.png").write_bytes(b"")
    with pytest.raises(ValueError, match="sha256"):
        zn.predict("1-048", tmp_path, net=object(), sha="")


def test_load_segmenter_names_the_default_when_it_is_absent(tmp_path):
    """The error a fresh clone gets."""
    with pytest.raises(FileNotFoundError, match="zones-seg"):
        zn.load_segmenter(zn.DEFAULT_MODEL, tmp_path)


# ------------------------------------------------------------ the eval re-mark


def test_remark_eval_never_touches_a_human_marked_page(tmp_path):
    """A page a human put in `eval` or marked a plate is a judgement."""
    for r in ("1-001", "1-002", "1-003", "1-004"):
        make_scan(tmp_path, r)
        zn.save_zones(
            r,
            [{"label": "MainZone-P", "x0": 0, "y0": 600, "x1": 100, "y1": 900}],
            tmp_path,
            split="train",
        )
    zn.set_split("1-001", "eval", tmp_path)
    zn.set_split("1-002", "plate", tmp_path)
    zn.remark_eval(tmp_path, 1.0, commit=True)
    s = zn.load_splits(tmp_path)
    assert s["1-001"] == "eval" and s["1-002"] == "plate"
    assert s["1-003"] == "eval" and s["1-004"] == "eval"


def test_remark_eval_reports_without_writing_unless_committed(tmp_path):
    for r in ("1-001", "1-002"):
        make_scan(tmp_path, r)
        zn.save_zones(
            r,
            [{"label": "MainZone-P", "x0": 0, "y0": 600, "x1": 100, "y1": 900}],
            tmp_path,
            split="train",
        )
    rep = zn.remark_eval(tmp_path, 0.5)
    assert rep["moved"] == 1 and rep["committed"] is False
    assert all(v == "train" for v in zn.load_splits(tmp_path).values())


def test_remark_eval_quotas_are_per_part(tmp_path):
    """The volumes were keyed in different ways, so each needs held-out pages."""
    for part, n in (("1", 10), ("2", 10)):
        for i in range(1, n + 1):
            r = f"{part}-{i:03d}"
            make_scan(tmp_path, r)
            zn.save_zones(
                r,
                [{"label": "MainZone-P", "x0": 0, "y0": 600, "x1": 100, "y1": 900}],
                tmp_path,
                split="train",
            )
    rep = zn.remark_eval(tmp_path, 0.2)
    assert {p["part"]: p["quota"] for p in rep["parts"]} == {"1": 2, "2": 2}


def test_independent_compares_the_two_stores_not_one_of_them_twice(tmp_path):
    """`read_zones`'s third positional is `with_points`: a store passed there reads gt
    both times."""
    make_scan(tmp_path, "1-048")
    zn.save_zones(
        "1-048",
        [{"label": "MainZone-P", "x0": 0, "y0": 600, "x1": 100, "y1": 900}],
        tmp_path,
        split="train",
    )
    assert zn._independent("1-048", tmp_path) is True  # no prediction at all
    # x differs here and is not compared: it comes from the configured column, never
    # from a human's ruling.
    write_page(tmp_path, "1-048", zn.MZDIR, y0=600, y1=900)
    assert zn._independent("1-048", tmp_path) is False
    write_page(tmp_path, "1-048", zn.MZDIR, y0=600, y1=1500)
    assert zn._independent("1-048", tmp_path) is True


def test_spread_takes_a_sample_not_a_prefix(tmp_path):
    """A contiguous run of the book is one chapter and one layout."""
    got = zn._spread(list(range(100)), 4)
    assert got == [0, 25, 50, 75]
    assert zn._spread([1, 2], 5) == [1, 2] and zn._spread([1, 2], 0) == []
