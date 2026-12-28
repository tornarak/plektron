"""`within:` and `part-of:` — where a thing is, against what it belongs to.

The Naukans are a Yupik people of a single village: `within: place:naukan` gives their
extent, `part-of: people:yupik` what they are. One field could not say both, and the
two edges, `tree_parent` and `kin_parent`, stay two functions.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import entities as E
from harness import geo


def write(root: Path, ident: str, body: str = "", **fields) -> Path:
    cls, _, slug = ident.partition(":")
    p = root / "edition" / "entities" / cls / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = "".join(f"- {k.replace('_', '-')}: {v}\n"
                   for k, v in fields.items() if v)
    p.write_text(
        f"# {ident} — {slug.title()}\n\n- by: ed\n- review: ed\n{rows}\n"
        f"## aliases\n\n| form | lang | auto | note |\n|---|---|---|---|\n"
        f"| {slug.title()} | | yes | |\n\n## gloss\n\n{body or '(unwritten)'}\n",
        encoding="utf-8")
    return p


# -- the field itself ---------------------------------------------------------

def test_a_hyphenated_field_name_actually_parses(tmp_path):
    """A `_FIELD` of `[a-z]+` would drop `- part-of:` with every gate passing."""
    write(tmp_path, "people:yupik")
    write(tmp_path, "people:naukans", part_of="people:yupik")
    rec = E.load(tmp_path)["people:naukans"]
    assert rec["part_of"] == "people:yupik"


def test_an_unknown_field_is_refused_rather_than_ignored(tmp_path):
    p = write(tmp_path, "place:x")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "- by: ed\n- review: ed\n", "- by: ed\n- review: ed\n- withn: land:y\n"),
        encoding="utf-8")
    with pytest.raises(E.Malformed) as e:
        E.parse(p.read_text(encoding="utf-8"))
    assert "withn" in str(e.value)


def test_a_retired_field_stays_inert(tmp_path):
    """Records may still carry `since:`, and refusing it would make dropping a field a
    migration of every record that had one."""
    p = write(tmp_path, "place:markova")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "- by: ed\n- review: ed\n", "- by: ed\n- review: ed\n- since: 1-021\n"),
        encoding="utf-8")
    assert "since" not in E.parse(p.read_text(encoding="utf-8"))


# -- what the gate says -------------------------------------------------------

def test_a_dangling_part_of_is_an_error(tmp_path):
    write(tmp_path, "people:naukans", part_of="people:nobody")
    errs = E.check(tmp_path)["errors"]
    assert any("part-of" in e and "resolves to nothing" in e for e in errs)


def test_an_entry_may_not_be_part_of_itself(tmp_path):
    """The one-step cycle, which a copied file makes, has its own message."""
    write(tmp_path, "people:x", part_of="people:x")
    errs = E.check(tmp_path)["errors"]
    assert any("names its own entry" in e for e in errs)


def test_a_part_of_cycle_is_caught_and_names_its_field(tmp_path):
    write(tmp_path, "people:a", part_of="people:b")
    write(tmp_path, "people:b", part_of="people:a")
    errs = E.check(tmp_path)["errors"]
    assert any("`part-of:` cycle" in e for e in errs), errs


def test_a_geographic_part_of_is_reported_as_a_misfiled_within(tmp_path):
    write(tmp_path, "land:chukotka")
    write(tmp_path, "people:x", part_of="land:chukotka")
    errs = E.check(tmp_path)["errors"]
    assert any("points at a place" in e for e in errs), errs


# -- the two hierarchies ------------------------------------------------------

def _yupik(tmp_path):
    write(tmp_path, "land:chukchi-peninsula")
    write(tmp_path, "place:naukan", within="land:chukchi-peninsula",
          geo="66.0267 -169.7019")
    # `geo:` stands in for the real record's `area:`, as a temp store has no
    # `edition/geo/` shapes.
    write(tmp_path, "people:yupik", geo="64.0 -172.0")
    write(tmp_path, "people:naukans", within="place:naukan",
          part_of="people:yupik")
    # No village of its own.
    write(tmp_path, "people:kavralit", part_of="people:yupik")
    return E.load(tmp_path)


def test_the_atlas_edge_takes_where_it_is(tmp_path):
    store = _yupik(tmp_path)
    assert E.tree_parent(store["people:naukans"]) == "place:naukan"
    assert "people:naukans" in E.children(store)["place:naukan"]


def test_the_class_edge_takes_what_it_belongs_to(tmp_path):
    """With one shared edge, `people:yupik` would lose the subgroups that hang from
    villages."""
    store = _yupik(tmp_path)
    assert E.kin_parent(store["people:naukans"], store) == "people:yupik"
    assert E.kin_parent(store["people:kavralit"], store) == "people:yupik"


def test_a_people_with_no_village_still_hangs_from_its_ethnicity(tmp_path):
    """`part-of:` alone, so both edges agree."""
    store = _yupik(tmp_path)
    assert E.tree_parent(store["people:kavralit"]) == "people:yupik"
    assert "people:kavralit" in E.children(store)["people:yupik"]


def test_a_non_people_never_inherits_along_part_of(tmp_path):
    """A `source:` part of a larger work is not somewhere because of it; that edge
    would put a bibliography on the map."""
    write(tmp_path, "source:whole")
    write(tmp_path, "source:chapter", part_of="source:whole")
    store = E.load(tmp_path)
    assert E.tree_parent(store["source:chapter"]) == ""
    assert E.kin_parent(store["source:chapter"], store) == "source:whole"


# -- the extent ---------------------------------------------------------------

def test_a_village_dwelling_people_takes_its_villages_extent(tmp_path):
    """Not its ethnicity's language area."""
    store = _yupik(tmp_path)
    box = geo.extent_of("people:naukans", store, tmp_path)
    village = geo.extent_of("place:naukan", store, tmp_path)
    assert box == village


def test_the_ethnicity_is_still_the_bound_where_there_is_no_village(tmp_path):
    """Otherwise the Reindeer and Maritime Chukchi, the Kavraˊlɪt and the Chuvans would
    be absent from the atlas."""
    store = _yupik(tmp_path)
    box = geo.extent_of("people:kavralit", store, tmp_path)
    assert box is not None
    assert box == geo.extent_of("people:yupik", store, tmp_path)


def test_the_worklist_sees_an_entity_that_hangs_from_part_of(tmp_path):
    """`geo.unlocated` has to follow the atlas edge; reading `within:` directly would
    drop these from the worklist."""
    store = _yupik(tmp_path)
    rows = {r["id"]: r for r in geo.unlocated(store, tmp_path)}
    assert "people:kavralit" in rows
    assert rows["people:kavralit"]["within"] == "people:yupik", \
        "the row names the edge it actually hangs from"
