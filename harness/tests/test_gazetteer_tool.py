"""`tools/gazetteer.py`'s offline half: the ranking, whose failures are silent.

A broken ranking still prints candidates, only in the wrong order.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from harness.tests.test_entities import entry

ROOT = Path(__file__).resolve().parent.parent.parent


def _tool():
    """Loaded by path: `tools/` is scripts, not a package. The module imports `requests`
    at the top."""
    pytest.importorskip("requests")
    spec = importlib.util.spec_from_file_location(
        "_gazetteer_tool", ROOT / "tools" / "gazetteer.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_gazetteer_tool"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_the_parent_shape_is_the_nearest_ancestor_that_has_one(tmp_path):
    """Reading `within:` once is not enough: a village's parent is often a land no source
    draws."""
    w = _tool()
    entry(tmp_path, "land:kamchatka", extra="- geo: region:kamchatka\n")
    entry(tmp_path, "land:olutora", extra="- within: land:kamchatka\n")
    entry(tmp_path, "place:golyghina", extra="- within: land:olutora\n")
    from harness.entities import load

    store = load(tmp_path)
    assert w._parent_shape("place:golyghina", store) == ("region:kamchatka", None)
    assert w._parent_shape("land:kamchatka", store) == ("", None)


def test_a_within_cycle_does_not_hang_the_walk(tmp_path):
    """`entity check` refuses a cycle, but an edit can make one between two runs of it."""
    w = _tool()
    entry(tmp_path, "land:a", extra="- within: land:b\n")
    entry(tmp_path, "land:b", extra="- within: land:a\n")
    from harness.entities import load

    assert w._parent_shape("land:a", load(tmp_path)) == ("", None)


def test_a_frame_is_taken_where_no_ancestor_carries_a_shape(tmp_path):
    """Chukotka and Northeast Siberia have no shape anywhere above them. Without the frame,
    `place:kamenskoye` matches a Kamenskoye in Tomsk oblast, 3,000 km away."""
    w = _tool()
    from harness.entities import load

    entry(tmp_path, "land:northeast-siberia",
          extra="- frame: 128.0 51.0 192.0 72.0\n")
    entry(tmp_path, "land:chukotka", extra="- within: land:northeast-siberia\n")
    entry(tmp_path, "place:x", extra="- within: land:chukotka\n")
    area, frame = w._parent_shape("place:x", load(tmp_path))
    assert area == ""
    assert frame == ("land:northeast-siberia", (128.0, 51.0, 192.0, 72.0))

    # A shape anywhere up the chain wins: a polygon says more than a box.
    entry(tmp_path, "land:chukotka", extra="- within: land:northeast-siberia\n"
                                           "- geo: region:chukchi-peninsula\n")
    assert w._parent_shape("place:x", load(tmp_path)) == \
        ("region:chukchi-peninsula", None)


def test_the_class_words_separate_a_river_from_the_village_on_it():
    """Searching `Хатырка` returns both, in the same place, so no coordinate test can
    separate them."""
    w = _tool()

    def reads(cls, desc):
        return any(x in desc.lower() for x in w.CLASS_WORDS[cls])

    assert reads("river", "river in Russia")
    assert not reads("river", "human settlement in Anadyrsky District")
    assert reads("place", "human settlement in Anadyrsky District")
    assert not reads("place", "river in Russia")
    assert reads("water", "bay of the Gulf of Anadyr")
    assert reads("land", "island in the United States of America")


def test_every_geographical_class_has_words_to_match_on():
    """A class with no words would rank every candidate equally, silently."""
    w = _tool()
    assert set(w.GEO_CLASSES) == set(w.CLASS_WORDS)


def test_the_user_agent_is_ascii():
    """An HTTP header is latin-1. An em-dash would raise on every call and surface as "no
    candidate carries a coordinate"."""
    _tool().UA.encode("latin-1")


def test_a_gap_from_the_entrys_own_point_reads_differently_by_class():
    """A `place:` is its coordinate, so two sources 0.5 km apart corroborate each other. A
    `land:` point is a nominal centre: two sources put the Chukchi Peninsula's 45.2 km
    apart, which says nothing about either."""
    w = _tool()
    assert "own point" in w._own_mark("place", 0.5)
    assert "not a finding" in w._own_mark("land", 45.2)
    assert "not a finding" in w._own_mark("water", 12.0)


def test_the_distance_is_kilometres_and_crosses_the_antimeridian():
    """Not degrees: at 65°N a degree of longitude is 47 km against a degree of latitude's
    111. Haversine takes the difference as `sin(dlon/2)²`, so 179.9 against −179.9 is
    0.2° apart and not 359.8."""
    w = _tool()
    assert 110 < w._km((65.0, 179.9), (66.0, 179.9)) < 112
    # 0.2° east-west is 9.4 km here, not 22.
    assert 9 < w._km((65.0, 179.9), (65.0, -179.9)) < 10
    assert w._km((65.0, 10.0), (65.0, 10.0)) == 0.0


def test_a_wkt_point_is_read_lon_then_lat():
    """SPARQL returns `Point(lon lat)`; the store writes latitude first. A transposed point
    falls outside the window and would be reported as a rejected candidate."""
    w = _tool()
    assert w._wkt("Point(179.0989 62.2753)") == (62.2753, 179.0989)
    assert w._wkt("Point(-174.6167 67.4667)") == (67.4667, -174.6167)
    assert w._wkt("http://example/not-a-point") == (None, None)
    assert w._wkt("Point(nonsense)") == (None, None)


def test_the_sparql_values_block_tags_cyrillic_as_russian():
    """Every literal in the block needs a language tag, and a Cyrillic name tagged `@en`
    matches nothing, silently."""
    w = _tool()
    import re

    seen = {}

    class _Fake:
        status_code = 200

        def raise_for_status(self): pass

        def json(self): return {"results": {"bindings": []}}

    # POSTed as a form body: a `VALUES` block over the whole store passes Wikidata's URL
    # limit and takes a `414`.
    def fake_post(url, data=None, **kw):
        seen["q"] = data["query"]
        return _Fake()

    old, w.SESSION.post = w.SESSION.post, fake_post
    try:
        w.sparql_names(["Хатырка", "Cape Navarin"])
    finally:
        w.SESSION.post = old
    values = re.search(r"VALUES \?name \{(.*?)\}", seen["q"], re.S).group(1)
    assert '"Хатырка"@ru' in values
    assert '"Cape Navarin"@en' in values


def test_the_prereform_fold_is_the_1918_reform_and_nothing_looser():
    """Bogoras prints pre-reform spelling and every gazetteer is post-reform.
    `Тилечики`/`Тиличики` is not the reform, so it stays a miss."""
    w = _tool()
    assert w._fold("Пусторѣцкъ") == w._fold("Пусторецк")
    assert w._fold("Мысъ Дежневъ") == w._fold("Мыс Дежнев")
    assert w._fold("Тилечики") != w._fold("Тиличики")
    # Mid-word ъ survived the reform and must not be stripped with the terminal.
    assert "ъ" in w._fold("объявление")


def test_a_generic_term_is_stripped_so_the_two_stores_meet():
    w = _tool()
    assert w._specific(w._fold("Tkachen Bay")) == w._specific(w._fold("Bukhta Tkachen"))
    assert w._specific(w._fold("Kresta Bay")) == w._specific(w._fold("Zaliv Kresta"))
    assert w._specific(w._fold("Baron Korff’s Bay")).startswith("baron korff")


def test_a_short_or_all_generic_name_indexes_under_nothing():
    """`big` or `red` would match half of Siberia, so the floor is four characters. The full
    name always indexes as well."""
    w = _tool()
    assert w._specific(w._fold("Big River")) == ""
    assert w._specific(w._fold("Red River")) == ""
    assert w._specific(w._fold("The Lake")) == ""
    assert w._specific(w._fold("Pike River")) == "pike"


def test_the_feature_codes_partition_the_four_classes():
    """`CAPE` is under `place:` on purpose: a headland is a point on the ground, not a
    region."""
    w = _tool()
    seen = set()
    for cls, codes in w.FCODES.items():
        assert not (codes & seen), f"{cls} shares a code with an earlier class"
        seen |= codes
    assert set(w.FCODES) == set(w.GEO_CLASSES)
    assert "CAPE" in w.FCODES["place"] and "BAY" in w.FCODES["water"]
    assert "STM" in w.FCODES["river"] and "ISL" in w.FCODES["land"]
