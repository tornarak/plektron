"""The shape store — `edition/geo/`, read-only, and the checks over it.

Compiled by `tools/build_geo.py` from sources that live outside the repository
and **tracked** for that reason; `edition/geo/SOURCES.md` is the provenance record
and carries the one licence condition (Asher 2007 is CC BY 4.0).

Nothing here writes, and nothing here imports a geometry library: the store is plain
GeoJSON, clipped, simplified and welded at the antimeridian at build time, with its
longitudes in one continuous window.

**A shape kind is never an entity class.** `langarea:chuk1273`, never `people:chuk1273`.
That is what lets one field hold both: a `geo:` member is a point if it is two numbers, a
shape if its kind is not an entity class, and an entity if it is (`entities._geo_member`).

**A union of shapes gets a row of its own in `listing`**, after the store's rows and never
among them: two polygons being one speaker area is a human's assertion in
`edition/entities/`, not a shape `edition/geo/` holds. Two entities may name the same
pair, so the row names every claimant.

**The checks here report and do not gate.** A disagreement between an authored `within:`
and the geometry says *one of two authored facts is wrong* and cannot say which.
"""
from __future__ import annotations

import json
import math
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from .layout import shared
from .parallel import ptrack

GEODIR = "edition/geo"

#: Longitudes in the store live in [LON_BASE, LON_BASE+360); anything above 180
#: is west of the antimeridian. The build writes it into `index.json`; this is the
#: fallback for a store without the field.
LON_BASE = 60.0

#: How far outside its own shape a `geo:` point may sit, in degrees: a river's point is
#: its mouth, which is *on* the watershed boundary. Nothing reads this.
POINT_SLACK = 0.05


#: Joins the shape ids of a union into one key (`composite_claims`).
AREA_SEP = ","


def geodir(root: Path = Path(".")) -> Path:
    return shared(root, GEODIR)


def _composite_row(members: list[str], rows: list[dict]) -> dict:
    """One synthesized row for a union of `members`: the keys a real index row has, plus
    `members`.

    **`precision` takes the worst member's**: a union is no better delineated than its
    coarsest part.
    """
    bs = [r.get("bounds") for r in rows if r.get("bounds")]
    kinds = sorted({r.get("kind", "") for r in rows})
    return {
        "id": AREA_SEP.join(members),
        "kind": kinds[0] if len(kinds) == 1 else "composite",
        "name": " + ".join(r.get("name", "") for r in rows),
        "members": " ".join(members),
        "composite": True,
        "points": sum(r.get("points", 0) or 0 for r in rows),
        "area_km2": sum(float(r.get("area_km2") or 0) for r in rows),
        "source": " + ".join(dict.fromkeys(r.get("source", "") for r in rows)),
        "precision": "low" if any(r.get("precision") == "low" for r in rows)
                     else ("high" if any(r.get("precision") for r in rows) else ""),
        "bounds": ([min(b[0] for b in bs), min(b[1] for b in bs),
                    max(b[2] for b in bs), max(b[3] for b in bs)] if bs else []),
    }


@lru_cache(maxsize=8)
def _index_cached(path: str, mtime: float) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    return {"window": doc.get("window", []),
            "lon_base": doc.get("lon_base", LON_BASE),
            "absent": doc.get("absent", {}),
            "shapes": {s["id"]: s for s in doc.get("shapes", [])}}


def index(root: Path = Path(".")) -> dict:
    """The census. Absence is an empty index, not an exception.

    A repository whose `edition/geo/` has not been built must still run every other verb;
    the caller decides whether emptiness matters. `entity check` decides it does, for a
    `geo:` that names a shape.

    Cached on mtime, so a running `edition serve` picks up a rebuilt store.
    """
    p = geodir(root) / "index.json"
    try:
        return _index_cached(str(p), p.stat().st_mtime)
    except OSError:
        return {"window": [], "lon_base": LON_BASE, "absent": {}, "shapes": {}}


def shape(ident: str, root: Path = Path(".")) -> dict:
    """One shape's FeatureCollection, or `{}`. One id, never a union's joined key."""
    row = index(root)["shapes"].get(ident)
    if not row:
        return {}
    try:
        return json.loads((geodir(root) / row["file"]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


# ------------------------------------------------------------ geometry

def rings(doc: dict, layer: str | None = None):
    """Every closed ring in a collection, as lists of (lon, lat), Polygon and
    MultiPolygon flattened together."""
    for f in doc.get("features", []):
        if layer and f["properties"].get("layer") != layer:
            continue
        g = f["geometry"]
        if g["type"] == "Polygon":
            polys = [g["coordinates"]]
        elif g["type"] == "MultiPolygon":
            polys = g["coordinates"]
        else:
            continue
        for poly in polys:
            for ring in poly:
                yield [(c[0], c[1]) for c in ring]


def polygons(doc: dict, layer: str | None = None):
    """The same rings, **grouped by polygon**: outer ring first, then its holes."""
    for f in doc.get("features", []):
        if layer and f["properties"].get("layer") != layer:
            continue
        g = f["geometry"]
        if g["type"] == "Polygon":
            polys = [g["coordinates"]]
        elif g["type"] == "MultiPolygon":
            polys = g["coordinates"]
        else:
            continue
        for poly in polys:
            yield [[(c[0], c[1]) for c in ring] for ring in poly]


def lines(doc: dict, layer: str = "rivers"):
    for f in doc.get("features", []):
        if f["properties"].get("layer") != layer:
            continue
        g = f["geometry"]
        parts = ([g["coordinates"]] if g["type"] == "LineString"
                 else g["coordinates"] if g["type"] == "MultiLineString" else [])
        for part in parts:
            yield [(c[0], c[1]) for c in part], f["properties"].get("sorder", 0)


def bounds(doc: dict):
    """(west, south, east, north) over every coordinate in the collection."""
    xs, ys = [], []
    for f in doc.get("features", []):
        def walk(c):
            if c and isinstance(c[0], (int, float)):
                xs.append(c[0])
                ys.append(c[1])
            else:
                for part in c:
                    walk(part)
        walk(f["geometry"]["coordinates"])
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def in_ring(pt, ring) -> bool:
    """Ray casting. The store's longitudes are continuous, so a ring spanning the
    antimeridian needs no special case."""
    x, y = pt
    inside = False
    n = len(ring)
    for i in range(n):
        x0, y0 = ring[i]
        x1, y1 = ring[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xc = (x1 - x0) * (y - y0) / (y1 - y0) + x0
            if x < xc:
                inside = not inside
    return inside


def in_shape(pt, doc: dict) -> bool:
    """Point inside any one of a collection's polygons, holes honoured by parity.

    Parity rather than winding order, which the sources do not follow consistently. The
    count is **per polygon and the polygons are OR'd**: counted across the whole
    collection, a point inside two overlapping polygons would read as outside.
    """
    return any(sum(1 for r in poly if in_ring(pt, r)) % 2 == 1
               for poly in polygons(doc))


def distance_to(pt, doc: dict) -> float:
    """Degrees from a point to the nearest vertex of a shape. 0 inside it.

    Approximate, never to be read as a measurement: enough to say whether a river's
    `geo:` point sits *on* its basin's boundary or somewhere else entirely.
    """
    if in_shape(pt, doc):
        return 0.0
    x, y = pt
    best = math.inf
    for ring in rings(doc):
        for rx, ry in ring:
            # Longitude degrees narrow with latitude.
            d = math.hypot((rx - x) * math.cos(math.radians(y)), ry - y)
            best = min(best, d)
    return best


def contains(outer: dict, inner: dict, sample: int = 200) -> float:
    """Fraction of `inner`'s vertices lying inside `outer`.

    Sampled, not exhaustive. A fraction, since a tributary basin 98% inside its trunk is
    a ridge rounded differently, and one 4% inside is a `within:` naming the wrong river.
    """
    pts = [p for ring in rings(inner) for p in ring]
    if not pts:
        return 0.0
    step = max(1, len(pts) // sample)
    pts = pts[::step]
    return sum(in_shape(p, outer) for p in pts) / len(pts)


# ------------------------------------------------- an entity's own extent

#: Half-height of the box a lone `geo:` point is given, in degrees of latitude.
#: Roughly a day's travel here.
POINT_BOX = 0.5

#: Latitude `point_box` clamps to, beyond which `1/cos` runs away. The store's
#: northernmost record is Wrangel, at about 71°.
POINT_BOX_MAX_LAT = 80.0


def point_box(lat: float, lon: float) -> tuple[float, float, float, float]:
    """A box around a keyed point that is **square on the ground, not in degrees**:
    `(west, south, east, north)`, the longitude widened by `1/cos(lat)`.

    Here and not in the framing, because an ancestor unions this box in too.
    """
    span = POINT_BOX / max(math.cos(math.radians(
        min(abs(lat), POINT_BOX_MAX_LAT))), 1e-6)
    return (lon - span, lat - POINT_BOX, lon + span, lat + POINT_BOX)


def children(store: dict) -> dict[str, list[str]]:
    """The tree inverted. **`entities.children`**, re-exported. Imported lazily, here and
    below, because `entities` imports this module at the top."""
    from .entities import children as _children
    return _children(store)


def geo_points(rec: dict) -> list[tuple[float, float]]:
    """`geo:`'s point members. **`entities.geo_points`**, re-exported."""
    from .entities import geo_points as _f
    return _f(rec)


def geo_shapes(rec: dict) -> list[str]:
    """`geo:`'s shape members. **`entities.geo_shapes`**, re-exported."""
    from .entities import geo_shapes as _f
    return _f(rec)


def geo_refs(rec: dict) -> list[str]:
    """`geo:`'s entity members. **`entities.geo_refs`**, re-exported."""
    from .entities import geo_refs as _f
    return _f(rec)


def relatives(ent_id: str, store: dict) -> list[str]:
    """Every ancestor and descendant. **`entities.relatives`**, re-exported."""
    from .entities import relatives as _relatives
    return _relatives(ent_id, store)


def common_ancestors(idents, store: dict) -> list[str]:
    """What contains all of these, nearest first. **`entities.common_ancestors`**,
    re-exported."""
    from .entities import common_ancestors as _common
    return _common(idents, store)


def member_extents(ent_id: str, store: dict,
                   root: Path = Path(".")) -> list[tuple[str, tuple]]:
    """Descendants no other layer of a map can identify, with their extents.

    **The complement of what gets drawn.** A descendant with a shape is a member, one with
    a point is a pin, and one with neither (Chukotka, on the Russian Far East's map) is
    descended *through* by `member_shapes`. An extent is legal to offer for it where a
    *boundary* would not be, and the caller draws it invisible: `compose` in
    `web/static/js/geomap.js`.
    """
    kids = children(store)
    out, seen = [], {ent_id}

    def walk(ident: str) -> None:
        for k in kids.get(ident, []):
            if k in seen:
                continue
            seen.add(k)
            rec = store.get(k)
            if rec is None:
                continue
            if not rec["geo"]:
                # A declared `frame:` stands in here, though `extent_of` ignores it
                # (`located` says why): `land:parapolsky-dol` has a frame, no shape, no
                # point and no children, and would otherwise be on no map.
                box = extent_of(k, store, root) or rec["frame"]
                if box:
                    out.append((k, box))
            walk(k)

    walk(ent_id)
    return out


def member_shapes(ent_id: str, store: dict, _seen=None) -> list[tuple[str, str]]:
    """The nearest descendants that have a shape, as `(entity, shape)`.

    Descends until a shape turns up, never one level only: the Russian Far East's children
    are Chukotka and Kamchatka, which no source draws.

    Pairs, because a hovered name must light its member on the map, a drawn member need
    not be a direct child, and two entities may share one shape. One pair per shape.
    """
    seen = _seen or set()
    if ent_id in seen:
        return []
    seen = seen | {ent_id}
    out = []
    for kid in children(store).get(ent_id, []):
        rec = store.get(kid)
        if rec is None:
            continue
        shapes = geo_shapes(rec)
        if shapes:
            out += [(kid, sid) for sid in shapes]
        else:
            out += member_shapes(kid, store, seen)
    return out


def extent_of(ent_id: str, store: dict, root: Path = Path("."),
              _seen=None) -> tuple | None:
    """What to frame a map of this entity on, in store longitudes.

    Four sources, unioned, never first-one-wins: its `geo:` shapes, its `geo:` points, the
    extents of the entities its `geo:` names, and **what lies beneath it**, whatever the
    entity has of its own, since a parent's map must show its children. A `people:` with
    none of these falls back to its parent's extent.

    An extent is a viewport and not a claim: computing one for Chukotka is legal where
    inferring a *boundary* would not be.

    Cycle-guarded although `entity check` gates acyclicity, because this runs inside a
    page render. **`seen` is a path guard and not a visited set**: it covers `geo:` edges
    and tree edges together, and a diamond is not pruned.
    """
    rec = store.get(ent_id)
    if rec is None:
        return None
    seen = _seen or set()
    if ent_id in seen:
        return None
    seen = seen | {ent_id}

    boxes = [bounds(shape(sid, root)) for sid in geo_shapes(rec)]
    boxes += [point_box(lat, _shifted(lon, index(root)))
              for lat, lon in geo_points(rec)]
    # A named entity's extent is transcluded, which is not containment: `people:naukans`
    # is not *inside* Naukan, it is the people of three villages.
    boxes += [extent_of(m, store, root, seen) for m in geo_refs(rec)]
    boxes += [extent_of(k, store, root, seen)
              for k in children(store).get(ent_id, [])]

    boxes = [b for b in boxes if b]
    # The parent's extent, for `people:` and for nothing else: a subgroup lives inside its
    # ethnicity's area by what the word means, so the parent's box is a true bound (never
    # a boundary). `place:pitlekai` inheriting Chukotka's would report it located when
    # `unlocated` should be asking somebody to place it. `tree_parent` takes `within:`
    # before `part-of:`: where it *is*, before what it belongs to.
    #
    # Terminates because the parent unions its children back in and this one is in `seen`.
    if not boxes and rec["class"] == "people":
        from .entities import tree_parent

        up = tree_parent(rec)
        if up:
            return extent_of(up, store, root, seen)
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def located(ent_id: str, store: dict, root: Path = Path(".")) -> bool:
    """Whether this entity has anywhere to put on a map, itself or below it.

    **A declared `frame:` counts here, and `extent_of` must ignore it.** A *parent* sizes
    itself on `extent_of`, and a frame is a viewport, usually wider than its subject, so
    unioning one in would inflate the ancestor with padding chosen for another map.
    """
    rec = store.get(ent_id)
    if rec is not None and rec["frame"]:
        return True
    return extent_of(ent_id, store, root) is not None


def listing(root: Path = Path(".")) -> dict:
    """The census, with the entity that claims each shape."""
    from .entities import load

    idx = index(root)
    store = load(root)
    claims = member_claims(store)

    rows = []
    for ident, s in sorted(idx["shapes"].items()):
        rows.append({
            "id": ident,
            "kind": s.get("kind", ""),
            "name": s.get("name", ""),
            "points": s.get("points", 0),
            "area_km2": int(s.get("area_km2") or 0),
            "claimed_by": " ".join(sorted(claims.get(ident, []))),
            "source": s.get("source", ""),
        })
    absent = [absent_row(k, v) for k, v in sorted(idx["absent"].items())]
    # The unions some entity has authored: see the module docstring.
    comp = []
    for spec, ids in sorted(composite_claims(store).items()):
        rows_for = [idx["shapes"].get(m) for m in spec.split(AREA_SEP)]
        if all(rows_for):
            row = _composite_row(spec.split(AREA_SEP), rows_for)
            comp.append({"id": spec, "name": row["name"],
                         "members": row["members"],
                         "claimed_by": " ".join(ids)})
    return {
        "scope": [{"shapes": len(rows),
                   "claimed": sum(1 for r in rows if r["claimed_by"]),
                   "window": " ".join(f"{v:.1f}" for v in idx["window"]),
                   "absent": len(absent),
                   "composites": len(comp)}],
        "shapes": rows,
        "composites": comp,
        "absent": absent,
    }


def absent_row(what: str, why) -> dict:
    """One `absent` entry, flattened: what was `sought`, in which `source`, and `why` it
    is not there. A plain string is the `why` of a Tier-1 code Asher draws no polygon for.
    """
    if isinstance(why, dict):
        return {"what": what, "sought": why.get("sought", ""),
                "source": why.get("source", ""), "why": why.get("why", "")}
    return {"what": what, "sought": "", "source": "asher2007", "why": why}


def member_claims(store: dict) -> dict[str, list[str]]:
    """`{shape id: [entity ids]}` — every shape member of every `geo:`.

    **A claim is one hop.** An entity that reaches a shape only through another
    entity's `geo:` does not claim it, or `unclaimed` would go quiet about shapes nobody
    has pointed at.
    """
    claims: dict[str, list[str]] = {}
    for rec in sorted(store.values(), key=lambda r: r["id"]):
        for m in geo_shapes(rec):
            claims.setdefault(m, []).append(rec["id"])
    return claims


def composite_claims(store: dict) -> dict[str, list[str]]:
    """`{shapes joined: [entity ids]}` for every `geo:` naming more than one.

    A grouping key for a report, not an id anything resolves; sorted, so two entities that
    name the same pair in either order share a row.
    """
    out: dict[str, list[str]] = {}
    for rec in sorted(store.values(), key=lambda r: r["id"]):
        shapes = geo_shapes(rec)
        if len(shapes) > 1:
            key = AREA_SEP.join(sorted(dict.fromkeys(shapes)))
            out.setdefault(key, []).append(rec["id"])
    return out


#: What a `within:` parent of each class cannot hold: `{parent class: (child classes that
#: are a finding, the reading)}`. Reports and never gates.
#:
#: **`land:` is never a finding under `water:`**: the Diomedes and St. Lawrence Island are
#: islands, and belong to no land region.
NESTING = {
    "place": (("place", "land", "water", "river"),
              "a point contains nothing"),
    "water": (("place", "river"),
              "a settlement or a drainage basin inside open water"),
}


def nesting(store: dict) -> list[dict]:
    """Every `within:` whose two classes cannot both be true. No geometry, so it speaks
    about the pairs `verify`'s containment cannot, where a shape is missing."""
    out = []
    for rec in sorted(store.values(), key=lambda r: r["id"]):
        parent = store.get(rec["within"]) if rec["within"] else None
        if not parent:
            continue
        bad, why = NESTING.get(parent["class"], ((), ""))
        if rec["class"] in bad:
            out.append({"child": rec["id"], "parent": parent["id"],
                        "reading": why})
    return out


#: How far from 180 an outer ring's edge may sit and still count as *on* the cut, in
#: degrees. Wider than `build_geo.MERIDIAN_SNAP`, which decides whether to move a vertex.
MERIDIAN_EPS = 0.05


def meridian(root: Path = Path(".")) -> list[dict]:
    """Shapes drawn as more than one piece cut at the antimeridian.

    `build_geo.prepare` welds the halves only where they meet (Natural Earth's 10m Wrangel
    Island has them 0.011° apart), and `geomap.js` strokes every ring, so an unwelded
    shape shows a line down its middle.

    Counts the outer rings that **end at** the meridian without crossing it. Exactly one
    is not reported: `langarea:chuk1273` stops at 180 because Asher drew it so. Nor is a
    seam between two shapes one entity claims: `people:chukchi`'s is an editorial decision
    recorded in `SOURCES.md`.
    """
    idx = index(root)
    out = []
    for ident, row in sorted(idx["shapes"].items()):
        doc = shape(ident, root)
        cut = 0
        for poly in polygons(doc):
            xs = [x for x, _ in poly[0]]
            lo, hi = min(xs), max(xs)
            if lo < 180.0 - MERIDIAN_EPS and hi > 180.0 + MERIDIAN_EPS:
                continue                      # crosses the meridian: welded
            if abs(hi - 180.0) <= MERIDIAN_EPS or abs(lo - 180.0) <= MERIDIAN_EPS:
                cut += 1
        if cut > 1:
            out.append({
                "shape": ident, "pieces": cut, "source": row.get("source", ""),
                "reading": "cut at the antimeridian and not welded — every ring "
                           "is stroked, so this draws a seam"})
    return out


def verify(root: Path = Path("."), tick: Callable | None = None) -> dict:
    """The geometry against what a human authored. Reports; never gates.

    - **nesting**: the two classes of a `within:` pair contradict each other (`NESTING`).
    - **meridian**: a shape left in pieces at 180 (`meridian`).
    - **containment**: a child and its `within:` parent both have a shape. Named as a
      *pair*: the geometry cannot say which of the two authored facts is wrong.
    - **shared**: a shape two entities claim, which is legal. A people and a subgroup
      inside it may both point at the one Asher polygon.
    - **unclaimed**, a shape nothing claims, and its inverse, **unlocated** (`unlocated`).
    """
    from .entities import load

    idx = index(root)
    store = load(root)
    docs: dict[str, dict] = {}

    def doc_for(ident: str) -> dict:
        if ident not in docs:
            docs[ident] = shape(ident, root)
        return docs[ident]

    containment, shared = [], []
    claims = member_claims(store)
    for rec in ptrack(sorted(store.values(), key=lambda r: r["id"]), tick):
        parent = store.get(rec["within"]) if rec["within"] else None
        if not parent:
            continue
        # One row per (child shape, parent shape) pair: the best pair, or the union,
        # would hide a disagreement.
        for child_id in geo_shapes(rec):
            for parent_id in geo_shapes(parent):
                frac = contains(doc_for(parent_id), doc_for(child_id))
                coarse = [i for i in (child_id, parent_id)
                          if idx["shapes"].get(i, {}).get("precision") == "low"]
                containment.append({
                    "child": rec["id"], "child_area": child_id,
                    "parent": parent["id"], "parent_area": parent_id,
                    "inside": round(frac, 3),
                    "coarse": " ".join(coarse),
                    "reading": _reading(
                        frac, bool(coarse),
                        parent_id.startswith("marine:")),
                })

    for ident, ids in sorted(claims.items()):
        if len(ids) > 1:
            shared.append({"shape": ident, "claimed_by": " ".join(ids)})

    unclaimed = sorted(i for i, s in idx["shapes"].items()
                       if s.get("kind") != "base" and i not in claims)
    open_rows = unlocated(store, root)
    nested = nesting(store)
    seams = meridian(root)
    return {
        "scope": [{"pairs_checked": len(containment),
                   "disagree": sum(1 for c in containment
                                   if c["reading"] == "disagrees"),
                   "nesting": len(nested),
                   "seams": len(seams),
                   "shared": len(shared),
                   "unclaimed": len(unclaimed),
                   "unlocated": len(open_rows)}],
        "nesting": nested,
        "meridian": seams,
        "containment": containment,
        "shared": shared,
        "unclaimed": [{"shape": i} for i in unclaimed],
        "unlocated": open_rows,
    }


def unlocated(store: dict, root: Path = Path(".")) -> list[dict]:
    """Entities inside a locatable subtree that nothing locates: an editor's worklist for
    supplying coordinates, which `entity locate` answers.

    **Scoped by the tree, not by class.** An entity counts if its tree parent is something
    the atlas can draw or anything beneath it is (`located`, the test `/atlas` picks its
    roots by); otherwise every person and source would be listed forever.

    `wants` says what would settle it: a thing whose children are drawn needs no shape of
    its own, and must not be asked for one.
    """
    from .entities import tree_parent

    kids = children(store)
    rows = []
    for rec in sorted(store.values(), key=lambda r: r["id"]):
        # **A shape, a point or a frame settles the row; a pointer does not.** An entity
        # whose `geo:` holds only other entities stays until `extent_of` resolves them.
        if geo_shapes(rec) or geo_points(rec) or rec["frame"]:
            continue
        if geo_refs(rec) and extent_of(rec["id"], store, root) is not None:
            continue
        # `tree_parent`, never `rec["within"]`: an ethnic subgroup hangs from `part-of:`
        # and would silently drop out.
        up = tree_parent(rec)
        parent = store.get(up) if up else None
        under = bool(parent) and located(parent["id"], store, root)
        # `located`, not `member_shapes`: a child's `geo:` point frames its parent as a
        # polygon does.
        beneath = located(rec["id"], store, root)
        if not under and not beneath:
            continue
        rows.append({
            "id": rec["id"],
            "canonical": rec["canonical"],
            # The tree edge, whichever field carried it.
            "within": up,
            "wants": ("its members located, then transcluded"
                      if geo_refs(rec)
                      else "its parent's extent, inherited"
                      if rec["class"] == "people" and not kids.get(rec["id"])
                      else "framed by its members" if beneath
                      else "a geo:"),
            "children": len(kids.get(rec["id"], [])),
        })
    return rows


#: The fraction at which a pair reads as contained. Vertices on a shared divide land
#: either side of it by rounding, which is a couple of percent.
EXACT = 0.98
#: The floor for a pair with a coarse member. The five true river relations with one
#: measure 0.70-0.87; a `within:` naming the wrong river measures far lower.
COARSE_FLOOR = 0.6


def _reading(frac: float, coarse: bool, marine_parent: bool = False) -> str:
    """What a containment fraction is allowed to be read as.

    Above 50,000 km² the delineator reverts to a coarse DEM and says so, and its boundary
    wanders by tens of kilometres, so a pair with a coarse member is held to
    `COARSE_FLOOR`; the caller's row names that member.

    **A `marine:` parent is not a container at all.** Natural Earth's marine polygons
    *tile* the ocean (Karaginskiy Gulf measures 0.068 against the Bering Sea it belongs
    to) and are drawn around land, so this geometry cannot witness either fact.
    """
    if marine_parent:
        return "not measurable — marine shapes tile rather than nest"
    if frac >= EXACT:
        return "contained"
    if coarse:
        return "consistent with a coarse delineation" if frac >= COARSE_FLOOR \
            else "disagrees"
    return "disagrees"


def _shifted(lon: float, idx: dict) -> float:
    base = idx.get("lon_base", LON_BASE)
    return lon + 360.0 if lon < base else lon


def boxes(idents, root: Path = Path("."), margin: float = 0.0) -> dict:
    """A box per id and their union — what a human writing a `frame:` needs.

    Entity ids and shape ids in one list, told apart by their prefix (see the module
    docstring). An entity's box is `extent_of`, a shape's is the polygon's own. Longitudes
    are in the store's shifted window, which `frame:` and `--frame` also take.

    `margin` is degrees on all four sides, *show this much more of the world*, on top of
    the padding `geomap.js`'s `Frame` already adds.
    """
    from .entities import ENTITY_CLASSES, load

    store = load(root)
    rows, got = [], []
    for i in idents:
        kind = str(i).partition(":")[0]
        if kind in ENTITY_CLASSES:
            box = extent_of(str(i), store, root)
            what = "entity" if str(i) in store else "unknown entity"
        else:
            doc = shape(str(i), root)
            box = bounds(doc) if doc else None
            what = "shape" if doc else "unknown shape"
        rows.append({"id": str(i), "kind": what,
                     "west": round(box[0], 4) if box else None,
                     "south": round(box[1], 4) if box else None,
                     "east": round(box[2], 4) if box else None,
                     "north": round(box[3], 4) if box else None})
        if box:
            got.append(box)

    if not got:
        return {"rows": rows, "union": []}
    w = min(b[0] for b in got) - margin
    s = min(b[1] for b in got) - margin
    e = max(b[2] for b in got) + margin
    n = max(b[3] for b in got) + margin
    return {
        "rows": rows,
        "union": [{
            "west": round(w, 4), "south": round(s, 4),
            "east": round(e, 4), "north": round(n, 4),
            "span_lon": round(e - w, 4), "span_lat": round(n - s, 4),
            "margin": margin,
            # The exact string `entity locate --frame` takes.
            "frame": f"{w:g} {s:g} {e:g} {n:g}",
        }],
    }
