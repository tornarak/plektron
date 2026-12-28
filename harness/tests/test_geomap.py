"""The shape store, and the facts a map is composed from.

The map itself (projection, frame, layers, tree) is `geomap.js`'s, tested under bun
in `harness/tests/js/`. Most of these run against the real, tracked `edition/geo/`.
None asserts that a delineation is correct; `geo verify` reports disagreements.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from harness import edition_ui, entities, geo

ROOT = Path(__file__).resolve().parent.parent.parent
PROJECT = ROOT / "jesup" / "bogoras-chukchi"
WORKSPACE = PROJECT.parent
built = pytest.mark.skipif(
    not (WORKSPACE / "edition" / "geo" / "index.json").exists(),
    reason="edition/geo/ has not been built — see tools/build_geo.py")


# ------------------------------------------------------------ the store

def test_an_unbuilt_store_is_empty_rather_than_an_error(tmp_path):
    assert geo.index(tmp_path)["shapes"] == {}
    assert geo.shape("watershed:anadyr", tmp_path) == {}


@built
def test_the_shape_kinds_are_disjoint_from_the_entity_classes():
    """A `geo:` member is a shape or an entity by its prefix alone, so no shape kind
    may also be an entity class."""
    kinds = {i.split(":")[0] for i in geo.index(PROJECT)["shapes"]}
    assert kinds and not (kinds & set(entities.ENTITY_CLASSES))


@built
def test_the_absences_are_rows_and_not_silences():
    """A people no source draws is in the census with its reason, so it does not look
    like one nobody has got to yet."""
    absent = geo.index(PROJECT)["absent"]
    assert {"ypk", "xcv"} <= set(absent)
    assert all(absent.values())


@built
def test_longitudes_are_continuous_across_the_antimeridian():
    """Chukotka runs past 180 rather than wrapping to -180, so containment, extents and
    culling can stay planar."""
    doc = geo.shape("watershed:anadyr", PROJECT)
    xs = [x for ring in geo.rings(doc) for x, _ in ring]
    assert max(xs) > 178
    assert min(xs) > 0


def _entity_text(*members: str) -> str:
    lines = "".join(f"- geo: {m}\n" for m in members)
    return ("# place:x — X\n\n- by: ed\n- review: mz\n- since: 1-021\n"
            f"{lines}\n## aliases\n\n| form | lang | auto | note |\n"
            "|---|---|---|---|\n\n## gloss\n\nx\n")


def test_a_member_whose_kind_is_an_entity_class_is_read_as_a_reference():
    rec = entities.parse(_entity_text("place:chukchee"))
    assert entities.geo_refs(rec) == ["place:chukchee"]
    assert entities.geo_shapes(rec) == []


def test_a_member_of_each_kind_parses_and_is_carried():
    rec = entities.parse(_entity_text(
        "watershed:anadyr", "66.05 -169.6", "place:uelen"))
    assert entities.geo_shapes(rec) == ["watershed:anadyr"]
    assert entities.geo_points(rec) == [(66.05, -169.6)]
    assert entities.geo_refs(rec) == ["place:uelen"]
    # And back out as authored.
    assert entities.spell_geo(rec) == [
        "watershed:anadyr", "66.05 -169.6", "place:uelen"]


def test_several_members_are_kept_apart_and_in_the_order_authored():
    rec = entities.parse(_entity_text("watershed:anadyr", "langarea:chuk1273"))
    assert entities.geo_shapes(rec) == ["watershed:anadyr", "langarea:chuk1273"]


def test_every_member_is_held_to_the_same_rule():
    """Not only the first. Anything but two degrees or a `kind:slug` is a typo."""
    with pytest.raises(entities.Malformed, match="three things"):
        entities.parse(_entity_text("watershed:anadyr", "bare-slug"))
    with pytest.raises(entities.Malformed, match="not two WGS84"):
        entities.parse(_entity_text("66.05 north"))


# ------------------------------------- several shapes on one entity

def test_a_union_is_reported_under_a_key_that_ignores_the_order_typed():
    """The key only groups rows of a report; nothing resolves it."""
    store = {
        "place:a": {"id": "place:a", "geo": [
            {"kind": "shape", "id": "langarea:b"},
            {"kind": "shape", "id": "langarea:a"}]},
        "place:b": {"id": "place:b", "geo": [
            {"kind": "shape", "id": "langarea:a"},
            {"kind": "shape", "id": "langarea:b"}]},
    }
    assert geo.composite_claims(store) == {
        "langarea:a,langarea:b": ["place:a", "place:b"]}


@built
def test_a_union_is_not_a_row_in_the_store():
    """A row for a union an entity authored would make the atlas claim a shape no
    source drew."""
    idx = geo.index(PROJECT)["shapes"]
    spec = "base:chukotka-east-of-meridian,langarea:chuk1273"
    assert spec not in idx and idx.get(spec) is None
    for m in spec.split(","):
        assert m in idx


@built
def test_a_composite_naming_a_shape_that_does_not_exist_is_absent():
    idx = geo.index(PROJECT)["shapes"]
    assert "langarea:chuk1273,watershed:nonesuch" not in idx
    assert idx.get("langarea:chuk1273,watershed:nonesuch") is None


@built
def test_the_members_of_a_union_are_drawn_one_by_one():
    """`geo.shape` takes one id. The Asher polygon stops at the antimeridian, and the
    Natural Earth land east of it carries the drawing past."""
    members = ["base:chukotka-east-of-meridian", "langarea:chuk1273"]
    docs = [geo.shape(m, PROJECT) for m in members]
    assert all(d.get("features") for d in docs)
    assert max(x for d in docs for r in geo.rings(d) for x, _ in r) > 180.0
    assert max(x for r in geo.rings(geo.shape("langarea:chuk1273", PROJECT))
               for x, _ in r) == 180.0


@built
def test_the_asher_polygon_is_left_exactly_as_its_publisher_drew_it():
    """An entity joins it to the land beyond; extending the speaker area itself would
    be inventing evidence."""
    doc = geo.shape("langarea:chuk1273", PROJECT)
    assert any(abs(x - 180.0) < 1e-9 for r in geo.rings(doc) for x, _ in r)
    assert geo.index(PROJECT)["shapes"]["langarea:chuk1273"]["source"] == "asher2007"


@built
def test_the_land_east_of_the_meridian_is_land_and_claims_nothing_else():
    """It does not say who speaks what; the entity file that names it does."""
    row = geo.index(PROJECT)["shapes"]["base:chukotka-east-of-meridian"]
    assert row["kind"] == "base" and row["source"].startswith("naturalearth-")
    w, s, e, n = row["bounds"]
    assert w >= 180.0                      # nothing west of the meridian
    assert e < 194.0                       # and nothing as far east as Alaska
    assert s > 63.9                        # nor as far south as St Lawrence I.


# ------------------------------------------------------------ containment

def _square(x0, y0, x1, y1) -> list:
    return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]


def _collection(*polys) -> dict:
    return {"type": "FeatureCollection",
            "features": [{"type": "Feature", "properties": {"layer": "test"},
                          "geometry": {"type": "Polygon", "coordinates": p}}
                         for p in polys]}


def test_two_overlapping_polygons_do_not_cancel_each_other_out():
    """The parity count is per polygon. Over the whole collection, a point inside two
    would cross an even number of rings and read as outside. The store has no
    overlapping pair, so this is a fixture."""
    doc = _collection(_square(0, 0, 10, 10), _square(5, 0, 15, 10))
    assert geo.in_shape((7, 5), doc)      # in both
    assert geo.in_shape((2, 5), doc)      # in the first only
    assert geo.in_shape((12, 5), doc)     # in the second only
    assert not geo.in_shape((20, 5), doc)


def test_a_hole_is_still_a_hole():
    """Found by counting crossings: winding order is only advisory in these sources."""
    ring = _square(0, 0, 10, 10)[0]
    hole = _square(4, 4, 6, 6)[0]
    doc = _collection([ring, hole])
    assert geo.in_shape((1, 1), doc)
    assert not geo.in_shape((5, 5), doc)


def test_polygons_groups_the_rings_that_rings_flattens():
    doc = _collection([_square(0, 0, 10, 10)[0], _square(4, 4, 6, 6)[0]],
                      _square(20, 0, 30, 10))
    assert len(list(geo.rings(doc))) == 3
    assert [len(p) for p in geo.polygons(doc)] == [2, 1]


@built
def test_containment_separates_a_true_relation_from_a_false_one():
    """On the real store true relations measure 0.68-0.82 and false ones 0.00-0.11;
    the floor sits in the gap."""
    true = geo.contains(geo.shape("watershed:kolyma", PROJECT),
                        geo.shape("watershed:omolon", PROJECT))
    false = geo.contains(geo.shape("watershed:anadyr", PROJECT),
                         geo.shape("watershed:omolon", PROJECT))
    assert true > geo.COARSE_FLOOR > false


def test_a_coarse_delineation_is_not_read_as_a_disagreement():
    """The delineator uses a coarse DEM above 50,000 km² and says so."""
    assert geo._reading(0.75, coarse=True) != "disagrees"
    assert geo._reading(0.75, coarse=False) == "disagrees"
    assert geo._reading(0.05, coarse=True) == "disagrees"


@built
def test_verify_reports_and_never_gates():
    r = geo.verify(PROJECT)
    assert set(r) == {"scope", "nesting", "meridian", "containment", "shared",
                      "unclaimed", "unlocated"}
    assert all("reading" in row for row in r["containment"])


@built
def test_a_composite_counts_as_a_claim_on_each_of_its_members():
    store = {"place:x": {"id": "place:x", "geo": [
        {"kind": "shape", "id": "langarea:chuk1273"},
        {"kind": "shape", "id": "watershed:anadyr"}]}}
    claims = geo.member_claims(store)
    assert claims["langarea:chuk1273"] == ["place:x"]
    assert claims["watershed:anadyr"] == ["place:x"]


def test_unlocated_is_scoped_by_the_tree_and_not_by_class(tmp_path):
    """The worklist `entity locate` answers. Only what sits above or below something
    the atlas can draw is on it, so a person or a source never is."""
    _store(tmp_path,
           ("place:top", ""),
           ("place:kid", "- within: place:top\n- geo: 66.0 170.0\n"),
           ("place:bare", "- within: place:top\n"),
           ("person:someone", ""))
    rows = {r["id"]: r for r in geo.unlocated(entities.load(tmp_path), tmp_path)}
    assert "place:bare" in rows and rows["place:bare"]["wants"] == "a geo:"
    assert rows["place:top"]["wants"] == "framed by its members"
    assert "place:kid" not in rows
    assert "person:someone" not in rows


@built
def test_a_shape_two_entities_claim_is_reported_and_not_refused():
    """Legal, since a people and a subgroup inside it may both name one Asher polygon.
    The live store has no such pair, so a new one fails here and gets looked at."""
    assert entities.check(PROJECT)["ok"]
    assert geo.verify(PROJECT)["shared"] == []


# ------------------------------------------------------------ the extent

def _store(tmp_path, *recs):
    for ident, extra in recs:
        cls, slug = ident.split(":")
        p = tmp_path / "edition" / "entities" / cls / f"{slug}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"# {ident} — {slug}\n\n- by: ed\n- review: ed\n- since: 1-021\n"
                     f"{extra}\n## aliases\n\n| form | lang | auto | note |\n|---|---|---|---|\n"
                     f"\n## gloss\n\nx\n", encoding="utf-8")
    return entities.load(tmp_path)


def test_a_parent_with_its_own_point_still_frames_its_children(tmp_path):
    """Framed on its own point alone, its children would fall outside its map."""
    store = _store(tmp_path,
                   ("place:p", "- geo: 66.0 170.0\n"),
                   ("place:c", "- within: place:p\n- geo: 60.0 178.0\n"))
    box = geo.extent_of("place:p", store, tmp_path)
    assert box[1] < 60.5 and box[2] > 177.5


def test_an_entity_with_nothing_beneath_it_has_no_extent(tmp_path):
    store = _store(tmp_path, ("place:p", ""))
    assert geo.extent_of("place:p", store, tmp_path) is None
    assert not geo.located("place:p", store, tmp_path)


def test_a_within_cycle_does_not_hang_the_extent_walk(tmp_path):
    """`entity check` refuses a cycle, but this runs inside a page render."""
    store = _store(tmp_path, ("place:a", "- within: place:b\n"),
                   ("place:b", "- within: place:a\n"))
    assert geo.extent_of("place:a", store, tmp_path) is None


# ------------------------------------------------------------ the map's facts


@built
def test_a_framed_descendant_is_on_the_map_and_nothing_else_is():
    """`member_shapes` descends through a shapeless node to the basins below, so
    Chukotka is on no layer of its parent's map and is offered as a box. A descendant
    with a shape or a point is drawn already and gets none."""
    store = entities.load(PROJECT)
    got = dict(geo.member_extents("land:russian-far-east", store, PROJECT))
    assert "land:chukotka" in got
    assert not any(store[e]["geo"] for e in got)


@built
def test_a_member_is_named_by_its_entity_and_not_by_its_shape():
    """Two entities may share one polygon, so the shape cannot identify the member."""
    store = entities.load(PROJECT)
    pairs = geo.member_shapes("river:kolyma", store)
    assert pairs and all(e in store and s.startswith("watershed:") for e, s in pairs)


@built
def test_the_index_is_reread_when_the_store_changes(tmp_path):
    """The cache is keyed on mtime, so `edition serve` picks up a rebuild without a
    restart."""
    d = tmp_path / "edition" / "geo"
    d.mkdir(parents=True)
    p = d / "index.json"
    p.write_text(json.dumps({"shapes": [{"id": "watershed:a", "file": "x.json"}]}))
    assert set(geo.index(tmp_path)["shapes"]) == {"watershed:a"}
    p.write_text(json.dumps({"shapes": [{"id": "watershed:b", "file": "x.json"}]}))
    import os
    os.utime(p, (0, 0))
    assert set(geo.index(tmp_path)["shapes"]) == {"watershed:b"}


# ------------------------------------------------------ the ontology's own check

def _nest(tmp_path, *pairs) -> list[dict]:
    """`nesting` over a store of nothing but `within:`; it reads no geometry."""
    from harness.tests.test_entities import entry

    for ident, parent in pairs:
        entry(tmp_path, ident,
              extra=f"- within: {parent}\n" if parent else "")
    return geo.nesting(entities.load(tmp_path))


def test_a_point_is_reported_as_containing_nothing(tmp_path):
    """A `place:` is a point, and a point holds nothing whatever its child is."""
    got = _nest(tmp_path, ("place:uelen", ""), ("land:chukotka", "place:uelen"))
    assert [(r["child"], r["parent"]) for r in got] == \
        [("land:chukotka", "place:uelen")]
    assert "point contains nothing" in got[0]["reading"]


def test_a_settlement_or_a_basin_inside_open_water_is_reported(tmp_path):
    """Kamenskoye stands on the river above Penzhina Bay, not in it; a drainage basin
    is dry ground too."""
    got = _nest(tmp_path,
                ("water:penzhina-bay", ""),
                ("place:kamenskoye", "water:penzhina-bay"),
                ("river:penzhina", "water:penzhina-bay"))
    assert {r["child"] for r in got} == {"place:kamenskoye", "river:penzhina"}


def test_an_island_inside_a_strait_is_not_a_finding(tmp_path):
    """Land inside water is what an island is, and one far offshore belongs to no land
    region; so the rule leaves `land:` out."""
    assert _nest(tmp_path,
                 ("water:bering-strait", ""),
                 ("land:diomede-islands", "water:bering-strait")) == []


def test_a_river_holding_a_town_and_a_sea_holding_a_bay_are_both_silent(tmp_path):
    """A `river:` is a watershed and holds the settlements in it."""
    assert _nest(tmp_path,
                 ("river:anadyr", ""), ("place:markovo", "river:anadyr"),
                 ("water:okhotsk-sea", ""),
                 ("water:penzhina-bay", "water:okhotsk-sea")) == []


@built
def test_the_committed_store_nests_coherently():
    assert geo.nesting(entities.load(PROJECT)) == []


def test_a_declared_frame_counts_as_located_and_extent_of_still_ignores_it(tmp_path):
    """A frame is a viewport, usually wider than its subject. The atlas can draw one
    from it, but `extent_of` is what a parent sizes itself on, and a frame would
    inflate that."""
    from harness.tests.test_entities import entry

    entry(tmp_path, "land:rfe", extra="- frame: 108.0 45.0 190.0 75.0\n")
    store = entities.load(tmp_path)
    assert geo.located("land:rfe", store, tmp_path)
    assert geo.extent_of("land:rfe", store, tmp_path) is None
    assert [r["id"] for r in geo.unlocated(store, tmp_path)] == []


def test_a_container_with_neither_is_still_a_worklist_row(tmp_path):
    from harness.tests.test_entities import entry

    entry(tmp_path, "land:chukotka")
    entry(tmp_path, "place:uelen", extra="- within: land:chukotka\n"
                                         "- geo: 66.16 -169.81\n")
    rows = {r["id"]: r for r in geo.unlocated(entities.load(tmp_path), tmp_path)}
    assert rows["land:chukotka"]["wants"] == "framed by its members"


def test_a_people_with_no_shape_falls_back_to_its_parents_extent(tmp_path):
    """A subgroup lives inside its people's area by definition, so the parent's box
    truly bounds it. The card says the extent is the parent's."""
    from harness.tests.test_entities import entry

    entry(tmp_path, "people:chukchi", extra="- geo: 66.0 -175.0\n")
    entry(tmp_path, "people:kavralit", extra="- within: people:chukchi\n")
    store = entities.load(tmp_path)
    assert geo.extent_of("people:kavralit", store, tmp_path) == \
        geo.extent_of("people:chukchi", store, tmp_path)
    assert geo.located("people:kavralit", store, tmp_path)


def test_the_fallback_is_scoped_to_peoples_and_terminates(tmp_path):
    """For any other class it would make every entity located. The parent unions its
    children back in, so the recursion is guarded by `seen`."""
    from harness.tests.test_entities import entry

    entry(tmp_path, "land:kamchatka", extra="- geo: 56.0 159.0\n")
    entry(tmp_path, "place:golyghina", extra="- within: land:kamchatka\n")
    store = entities.load(tmp_path)
    assert geo.extent_of("place:golyghina", store, tmp_path) is None

    entry(tmp_path, "people:a", extra="- within: people:b\n")
    entry(tmp_path, "people:b", extra="- within: people:a\n")
    assert geo.extent_of("people:a", entities.load(tmp_path), tmp_path) is None


def test_a_marine_parent_is_reported_as_not_measurable():
    """Natural Earth's marine polygons tile the ocean and go round land: Karaginskiy
    Gulf abuts the Bering Sea and measures 0.068 against it. So a low share there says
    nothing against the `within:`."""
    assert geo._reading(0.068, False, True).startswith("not measurable")
    assert geo._reading(0.999, False, True).startswith("not measurable")
    # Where the parent is not marine, nothing changes.
    assert geo._reading(0.999, False, False) == "contained"
    assert geo._reading(0.5, False, False) == "disagrees"
    assert geo._reading(0.8, True, False).startswith("consistent")


@built
def test_a_framed_entity_with_nothing_else_still_draws():
    """`land:parapolsky-dol` has a `frame:` and no shape or point. The frame serves its
    own map and its box on the parent's; `extent_of` ignores it.

    `leaf` is the live store less the Dol's descendants, so filing something under it
    cannot break this."""
    store = entities.load(PROJECT)
    rec = store.get("land:parapolsky-dol")
    assert rec and rec["frame"] and not rec["geo"]
    # `own` is the box a map is composed on, and nothing is drawn without one.
    own = edition_ui.atlas_data(ROOT, store)["entities"]["land:parapolsky-dol"]["own"]
    assert own, "a framed entity should have a map of its own"

    leaf = {k: v for k, v in store.items()
            if v.get("within") != "land:parapolsky-dol"}
    assert geo.extent_of("land:parapolsky-dol", leaf, PROJECT) is None
    assert edition_ui.atlas_data(ROOT, leaf)["entities"]["land:parapolsky-dol"][
        "own"] == list(rec["frame"])

    boxes = dict(geo.member_extents(rec["within"], leaf, PROJECT))
    assert boxes.get("land:parapolsky-dol") == rec["frame"]

    # The frame is only the fallback there: a framed entity with something to derive an
    # extent from uses that. `land:chukotka` is framed and has many children.
    framed_parent = store["land:chukotka"]
    assert framed_parent["frame"] and not geo.geo_shapes(framed_parent)
    live = dict(geo.member_extents(framed_parent["within"], store, PROJECT))
    derived = geo.extent_of("land:chukotka", store, PROJECT)
    assert derived is not None, "the fixture must have something to derive from"
    assert live.get("land:chukotka") == derived


# ------------------------------------------------- the seam nothing could see

def _geo_store(tmp_path, ident, polys):
    """A one-shape store. `polys` is a list of outer rings, each (lon, lat)."""
    d = tmp_path / "edition" / "geo"
    (d / "region").mkdir(parents=True, exist_ok=True)
    (d / "region" / "x.json").write_text(json.dumps({
        "type": "FeatureCollection", "properties": {},
        "features": [{"type": "Feature", "properties": {},
                      "geometry": {"type": "MultiPolygon",
                                   "coordinates": [[p] for p in polys]}}]}))
    (d / "index.json").write_text(json.dumps({
        "window": [79.5, 39.7, 216.9, 76.6], "lon_base": 60.0, "absent": {},
        "shapes": [{"id": ident, "kind": "region", "file": "region/x.json",
                    "source": "test"}]}))
    return tmp_path


def test_a_shape_cut_at_the_meridian_is_reported(tmp_path):
    """`geomap.js` strokes one path per ring, so a shape left in two halves at 180 gets
    a line down its middle."""
    _geo_store(tmp_path, "region:w", [
        [(178.6, 71.0), (180.0, 71.0), (180.0, 71.5), (178.6, 71.5), (178.6, 71.0)],
        [(180.0, 71.1), (182.5, 71.1), (182.5, 71.4), (180.0, 71.4), (180.0, 71.1)],
    ])
    rows = geo.meridian(tmp_path)
    assert [r["shape"] for r in rows] == ["region:w"]
    assert rows[0]["pieces"] == 2


def test_a_ring_that_crosses_the_meridian_is_the_healthy_case(tmp_path):
    _geo_store(tmp_path, "region:w", [
        [(178.6, 71.0), (182.5, 71.0), (182.5, 71.5), (178.6, 71.5), (178.6, 71.0)],
    ])
    assert geo.meridian(tmp_path) == []


def test_one_piece_stopping_at_the_meridian_is_not_a_seam(tmp_path):
    """`langarea:chuk1273` stops at 180 because that is where Asher drew it."""
    _geo_store(tmp_path, "langarea:c", [
        [(170.0, 66.0), (180.0, 66.0), (180.0, 68.0), (170.0, 68.0), (170.0, 66.0)],
    ])
    assert geo.meridian(tmp_path) == []


@built
def test_the_committed_store_draws_no_seam():
    """Held by `MERIDIAN_SNAP` and the Wrangel override in `tools/build_geo.py`."""
    assert geo.meridian(PROJECT) == []


# ---------------------------------------------------- a selection, not a subject

def test_a_common_ancestor_is_strict_and_nearest_first(tmp_path):
    """Strict, because a selection is never its own frame: a shape is shown inside its
    container to say where it is."""
    from harness.entities import common_ancestors
    from harness.tests.test_entities import entry

    for ident, parent in (("place:top", ""), ("place:mid", "place:top"),
                          ("place:a", "place:mid"), ("place:b", "place:mid")):
        entry(tmp_path, ident, extra=f"- within: {parent}\n" if parent else "")
    store = entities.load(tmp_path)
    assert common_ancestors(["place:a", "place:b"], store) == \
        ["place:mid", "place:top"]
    assert common_ancestors(["place:mid", "place:a"], store) == ["place:top"]
    assert common_ancestors(["place:top"], store) == []


@built
def test_a_keyed_point_is_boxed_square_on_the_ground():
    """The sides are the same distance, not the same number of degrees: a degree of
    longitude is `cos(lat)` of one of latitude, 0.41 at 66°N."""
    store = entities.load(PROJECT)
    for ident in ("place:uelen", "place:markovo"):
        rec = store[ident]
        assert entities.geo_points(rec) and not entities.geo_shapes(rec), \
            f"{ident} is not a bare point"
        w, s, e, n = geo.extent_of(ident, store, PROJECT)
        wide = (e - w) * math.cos(math.radians((s + n) / 2))
        assert abs(wide / (n - s) - 1.0) < 0.01


def test_the_widening_stops_short_of_the_pole():
    """`1/cos` runs away at 90°. Nothing in this store is near the clamp."""
    w, s, e, n = geo.point_box(89.9, 170.0)
    assert n - s == 2 * geo.POINT_BOX
    assert (e - w) / 2 == pytest.approx(
        geo.POINT_BOX / math.cos(math.radians(geo.POINT_BOX_MAX_LAT)))
