#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["shapely>=2.0"]
# ///
"""Compile `edition/geo/` from sources that live outside the repository.

The sources (`scratch/`) are gitignored, so **the compiled store has to be tracked**: a
clone cannot rebuild it. `edition/geo/SOURCES.md` is the provenance record and is
authored by hand. `shapely` is declared inline (PEP 723), a build-time cost only.

**The antimeridian.** Chukotka spans 180 degrees, where a ring stepping 179.9 -> -179.9
crosses itself in a planar library. Two hazards, one recipe:

  - a *regional* shape cut at the meridian into two half-polygons (RFC 7946) would
    render as two halves at opposite edges of the map;
  - a *global* base layer whose Eurasia polygon runs from -10 to 190 degrees would be
    torn in half by "add 360 to the negatives".

So: clip in NATIVE coordinates against two boxes, one either side of the meridian; shift
the western box's result by +360; union the two. Everything downstream lives in one
continuous longitude window.

**What it reports and never repairs.** A shape whose simplification produces an invalid
ring keeps its unsimplified geometry. Nothing is `.buffer(0)`'d, which silently changes
what a shape claims. A shape that touches the meridian with no counterpart on the other
side is reported as clipped, not closed up: Asher's Chukchi polygon stops at 180, and
that is a fact about the source.
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path

import numpy as np
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parent.parent
WATERSHEDS = REPO / "scratch" / "watersheds"
LANGUAGES = REPO / "scratch" / "languages.geojson"
NATURALEARTH = REPO / "scratch" / "naturalearth"
TRACED = REPO / "scratch" / "geojson"
OUT = REPO / "jesup" / "edition" / "geo"

#: Shapes **the editor drew** in QGIS, the only source here that is not a publisher's
#: file: the warrant is a human's act, so one is **not interchangeable with a sourced
#: shape**. `source: editor` carries that to `geo list`, the entity card and the index.
#:
#: **Selected by this table, never by whatever the file holds**: the working layer in
#: `scratch/` is where a half-finished tracing lives. A table entry the file does not
#: carry is a note.
#:
#: Each is `(id, title, basis)`; `basis` is prose, what the tracing was made over.
TRACED_SHAPES = {
    "bogoraspass2_islands.geojson": {
        "Ipeˊkut": ("region:ipekut", "Ipeˊkut",
                    "traced by the editor in QGIS"),
        "Kihiˊni (island)": ("region:kihini", "Kihiˊni",
                             "traced by the editor in QGIS"),
    },
    "bogoras_bays.geojson": {
        "Gizhiga Bay": ("marine:gizhiga-bay", "Gizhiga Bay",
                        "traced by the editor in QGIS"),
        "Penzhina Bay": ("marine:penzhina-bay", "Penzhina Bay",
                         "traced by the editor in QGIS"),
    },
}

#: The Natural Earth **10m** gazetteer layers, and the named features this edition takes
#: from them: subjects, so finer than the 50m coastline, which is context.
#:
#: **Selected by this table, never by keyword**: "Chukchi" matches a sea, a range and a
#: peninsula, and picking one is a human's act. The name on the left is exactly as the
#: source spells it, capitals and abbreviation included; a miss is a note.
NE_GAZETTEER = {
    "ne_10m_geography_regions_polys.geojson": {
        "CHUKCHI PENINSULA": ("region:chukchi-peninsula", "Chukchi Peninsula"),
        "St. Lawrence I.": ("region:st-lawrence-island", "St. Lawrence Island"),
        "KAMCHATKA PENINSULA": ("region:kamchatka", "Kamchatka Peninsula"),
        "Wrangel I.": ("region:wrangel-island", "Wrangel Island"),
        "Karaginskiy I.": ("region:karagha-island", "Karaginskiy Island"),
        "Bear Is.": ("region:bear-islands", "Bear Islands"),
    },
    "ne_10m_geography_marine_polys.geojson": {
        "Chaun Bay": ("marine:chaun-bay", "Chaun Bay"),
        "Bering Sea": ("marine:bering-sea", "Bering Sea"),
        "Sea of Okhotsk": ("marine:okhotsk-sea", "Sea of Okhotsk"),
        "Gulf of Anadyr'": ("marine:anadyr-bay", "Gulf of Anadyr"),
        "Karaginskiy Gulf": ("marine:karagha-bay", "Karaginskiy Gulf"),
        # Taken although no entity is named after it, Bogoras never naming it. Natural
        # Earth's marine polygons tile rather than nest, so the Sea of Okhotsk has a
        # gulf-shaped hole, where `water:penzhina-bay` and `water:gishiga-bay` sit.
        # `water:okhotsk-sea` composes the two in its `area:`, which is where an
        # inference no source made belongs.
        "Shelikhova Gulf": ("marine:shelikhov-gulf", "Shelikhov Gulf"),
    },
}

#: Not taken from the marine layer: `Smith Sound`, in Greenland, outside the window and
#: named once as a comparandum; and `Arctic Ocean` and `North Pacific Ocean`, which
#: clipped to the window are rectangles that say nothing.

#: The regions layer capitalizes its keys, the marine layer does not.
NE_NAME_KEYS = ("NAME", "name")

#: The land east of the antimeridian, cut from Natural Earth by a declared rule
#: and emitted as an ordinary `base:` shape. **It asserts nothing about speech.**
#:
#: `langarea:chuk1273` stops at 180 because that is where Asher drew it, and closing it
#: up here would invent evidence (`SOURCES.md`). The join is a human's: `area:
#: langarea:chuk1273, base:chukotka-east-of-meridian` on the entity, by `harness entity
#: locate`.
#:
#: **Not a longitude box**: in the shifted frame East Cape sits at 190.4, St. Lawrence
#: Island at 190 and the Seward Peninsula at 195. The rule is topological: the land
#: component that touches the Asher polygon, which is the Asian mainland, intersected
#: with the half-plane east of 180. Alaska and the islands are other components.
EAST_OF_MERIDIAN = "base:chukotka-east-of-meridian"
EAST_SEED = "langarea:chuk1273"

#: Longitudes are normalized into [LON_BASE, LON_BASE+360). The westernmost source shape
#: starts at 81E, so the wrap point never falls inside a shape that survives the clip.
LON_BASE = 60.0

#: Outer bounds on the clip window, which is otherwise the padded union extent of the
#: declared shapes, **the language areas included** (`compute_window`): one computed
#: from the watersheds alone would drop the American ones. A clip window, not a
#: viewport: a generous one costs only base-layer size.
REGION_MAX = (60.0, 35.0, 240.0, 80.0)   # west, south, east(shifted), north

#: Simplification tolerance in degrees, per layer; 0.01 is ~1 km of latitude, below the
#: width of the line a browser draws for a basin. The base layers are coarser because
#: they are context, and land is one ring spanning the store, so every card carries it
#: whole. `traced` is finer because the islands are 8 and 25 km across.
TOLERANCE = {"watershed": 0.01, "rivers": 0.01, "langarea": 0.02, "base": 0.08,
             "graft": 0.03, "traced": 0.002}

#: **The book's own coast, grafted in at 1:10m**, in normalized longitudes: the editor's
#: box, the Kurils to Wrangel Island, Russkoye Ustye to St Lawrence Island. Outside it
#: the base is 1:50m, which leaves 33 of the 94 located places more than 3 km off land;
#: the graft leaves 6 (`SOURCES.md`). A coast crossing the edge changes resolution there.
GRAFT = (149.0, 43.5, 191.5, 72.0)

#: Coordinate decimals in the compiled file: ~100 m, finer than the simplification.
PRECISION = 3

#: How far from 180 a vertex may sit and still be pulled onto it, in degrees: the union
#: only welds halves that meet, and some publishers' do not (Natural Earth's 10m Wrangel
#: Island leaves an 0.011° gap). Under a kilometre at these latitudes, and applied to
#: the cut line and nowhere else.
MERIDIAN_SNAP = 0.02

#: Gazetteer shapes taken from the *land* layer instead of the 10m regions one that names
#: them, each with the box that selects it. Every land component inside the box is taken.
#:
#: The 10m regions layer draws Wrangel Island cut at the antimeridian and *pinched*: the
#: eastern lobe meets 180 at a single vertex, so there is no shared boundary to dissolve
#: and snapping does not help; it stays two polygons with a seam between. The land layer
#: draws it whole. The box's east edge must stay short of Herald Island, at 184.3.
LAND_INSTEAD = {
    "region:wrangel-island": (177.0, 70.0, 183.5, 72.5),
}

#: The Asher 2007 polygons this edition draws, by glottocode, the source's own id.
#: Selected by the Tier-1 codes, checked against the title of every Asher feature north
#: of 50 degrees. The source has none for `ypk`, `xcv`, Tundra Yukaghir or Kerek
#: (`ABSENT`); the Alaskan Yupik areas are comparanda of `ypk`, **never stand-ins**.
LANGAREAS = {
    "chuk1273": ("Chukchi", "ckt"),
    "kory1246": ("Koryak", "kpy"),
    "itel1242": ("West Itelmen", "itl"),
    "even1260": ("Even (Lamut)", "eve"),
    "even1259": ("Evenki", ""),
    "yaku1245": ("Sakha (Yakut)", ""),
    "sout2750": ("Southern Yukaghir", ""),
    "cent2127": ("Central Alaskan Yupik", ""),
    "paci1278": ("Pacific Gulf Yupik", ""),
    "nort2943": ("North Alaskan Inupiatun", "ipk"),
    "nort2945": ("Seward Alaska Inupiatun", "ipk"),
    "aleu1260": ("Aleut", ""),
}

#: What this edition looked for and no source in hand draws, written into `index.json` so
#: that "no source has it" is told from "nobody has looked". Each row says what was
#: `sought` and in which `source`: a language Asher omits and a strait no gazetteer
#: carries are different claims (`SOURCES.md`).
ABSENT = {
    "ypk": {
        "sought": "Siberian Yupik speaker area",
        "source": "asher2007",
        "why": "The book's “Asiatic Eskimo”. Asher 2007 draws the Alaskan "
               "Yupik varieties and no Asian one; they are its comparanda, "
               "not substitutes for it.",
    },
    "xcv": {"sought": "Chuvan speaker area", "source": "asher2007",
            "why": "No polygon in Asher 2007."},
    "kerek": {"sought": "Kerek speaker area", "source": "asher2007",
              "why": "No polygon in Asher 2007."},
    "yukaghir-tundra": {
        "sought": "Tundra (Northern) Yukaghir speaker area",
        "source": "asher2007",
        "why": "Asher 2007 draws Southern Yukaghir only.",
    },
    "bering-strait": {
        "sought": "Bering Strait, as an area",
        "source": "naturalearth-10m marine and regions",
        "why": "Neither layer carries it: the marine gazetteer names 32 "
               "straits worldwide and not this one, and hydrographic sources "
               "generally draw a strait as a line between two capes rather "
               "than as an extent. The map therefore frames the strait, "
               "without claiming a boundary nothing in hand draws.",
    },
}


def slug(text: str) -> str:
    """A filename-safe id from a source's own name."""
    text = unicodedata.normalize("NFD", text).lower()
    return "".join(c if c.isalnum() else "-" for c in text).strip("-")


# ------------------------------------------------------------ the meridian

def _on_meridian(geom):
    """Pull every vertex within `MERIDIAN_SNAP` of 180 onto it exactly, so that
    `unary_union` finds a shared edge to dissolve. Only x moves."""
    from shapely.ops import transform

    def snap(x, y, z=None):
        try:
            x = np.where(np.abs(np.asarray(x) - 180.0) <= MERIDIAN_SNAP,
                         180.0, x)
        except Exception:                                     # noqa: BLE001
            if abs(x - 180.0) <= MERIDIAN_SNAP:
                x = 180.0
        return (x, y) if z is None else (x, y, z)

    return transform(snap, geom)


def prepare(geom, window):
    """Clip to the region and land in one continuous longitude window.

    The order matters: clip in NATIVE coordinates against two boxes, shift only the
    western piece, snap both to 180 (`MERIDIAN_SNAP`), then union, which welds a shape
    its publisher cut at the meridian. `None` where nothing is left.
    """
    w, s, e, n = window
    east = geom.intersection(box(w, s, min(e, 180.0), n))
    parts = [east] if not east.is_empty else []
    if e > 180.0:
        west = geom.intersection(box(-180.0, s, e - 360.0, n))
        if not west.is_empty:
            from shapely.affinity import translate
            parts.append(translate(west, xoff=360.0))
    if not parts:
        return None
    parts = [_on_meridian(p) for p in parts]
    # Never `shapely.ops.snap(west, east, tol)`: at Wrangel Island's pinch it makes
    # invalid rings and `unary_union` raises. `LAND_INSTEAD` handles that island.
    out = unary_union(parts) if len(parts) > 1 else parts[0]
    return None if out.is_empty else out


def polygonal(geom):
    """The polygonal parts of a geometry, or `None` if it has none.

    Clipping a polygon against a box also returns points and lines wherever the boundary
    merely *grazes* the cut, and a stray LineString would draw as a hairline off the
    coast. Filtered, never `.buffer(0)`'d (module docstring).
    """
    parts = [g for g in getattr(geom, "geoms", [geom])
             if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_empty]
    if not parts:
        return None
    return unary_union(parts) if len(parts) > 1 else parts[0]


def touches_meridian(geom) -> bool:
    """True where a shape has a vertex sitting on 180 exactly.

    After `prepare` has welded any counterpart, that is a shape the source truncated
    there, as Asher's Chukchi is.
    """
    for x, _y in coords(mapping(geom)):
        if abs(x - 180.0) < 1e-9:
            return True
    return False


def coords(geo):
    """Every (x, y) in a GeoJSON geometry mapping, whatever its nesting."""
    def walk(c):
        if c and isinstance(c[0], (int, float)):
            yield (c[0], c[1])          # a third (z) ordinate is dropped
        else:
            for part in c:
                yield from walk(part)
    yield from walk(geo["coordinates"])


def round_geo(geo, precision=PRECISION):
    def walk(c):
        if c and isinstance(c[0], (int, float)):
            return [round(c[0], precision), round(c[1], precision)]
        return [walk(part) for part in c]
    return {"type": geo["type"], "coordinates": walk(geo["coordinates"])}


def reduce(geom, tol: float, label: str, notes: list[str]):
    """Simplify, and keep the original where simplifying broke it."""
    small = geom.simplify(tol, preserve_topology=True)
    if small.is_empty:
        notes.append(f"{label}: simplification emptied it — kept unsimplified")
        return geom
    if not small.is_valid:
        notes.append(f"{label}: simplification produced an invalid ring — "
                     f"kept unsimplified (not buffer(0)'d: that would change "
                     f"what the shape claims)")
        return geom
    return small


# ------------------------------------------------------------ the sources

def read_watersheds(window, notes):
    """One basin per file: the watershed polygon, plus the top two Strahler
    orders of its river network.

    The lower orders are dropped for legibility, not quality: the Anadyr's full network
    is 589 segments in a card 20 rem wide.
    """
    out = {}
    for path in sorted(WATERSHEDS.glob("*.geojson")):
        doc = json.loads(path.read_text())
        name = doc["properties"]["name"]
        ident = f"watershed:{slug(path.stem)}"
        feats = doc["features"]
        sheds = [f for f in feats if f["properties"]["layer"] == "watershed"]
        rivers = [f for f in feats if f["properties"]["layer"] == "rivers"]
        orders = sorted({f["properties"]["sorder"] for f in rivers})
        floor = orders[-2] if len(orders) > 1 else (orders[0] if orders else 0)
        keep = [f for f in rivers if f["properties"]["sorder"] >= floor]

        shed = prepare(unary_union([shape(f["geometry"]) for f in sheds]), window)
        if shed is None:
            notes.append(f"{ident}: falls outside the region — skipped")
            continue
        shed = reduce(shed, TOLERANCE["watershed"], ident, notes)

        lines = []
        for f in keep:
            g = prepare(shape(f["geometry"]), window)
            if g is None or g.is_empty:
                continue
            lines.append((reduce(g, TOLERANCE["rivers"], ident, notes),
                          f["properties"]["sorder"]))

        area = float(str(doc["properties"].get("area_km2", "0")).replace(",", ""))
        # The service says in `message` when it fell back to a coarse DEM: above
        # 50,000 km², or with an outlet outside the high-resolution extent (the
        # Indigirka). Keep it: every containment disagreement measured so far involves
        # such a basin, and without it the hierarchy would look wrong.
        message = doc["properties"].get("message", "")
        out[ident] = {
            "id": ident, "kind": "watershed", "name": name.replace("_", " "),
            "area_km2": area, "source": "mghydro",
            "precision": "low" if ("low-precision" in message
                                   or "high-re" in message) else "high",
            "message": message,
            "wid": doc["properties"].get("wid", ""),
            "retrieved": doc["properties"].get("retrieved", ""),
            "rivers_kept": len(lines), "rivers_total": len(rivers),
            "sorder_floor": floor,
            "_shape": shed, "_lines": lines,
        }
    return out


def read_langareas(window, notes):
    doc = json.loads(LANGUAGES.read_text())
    found = {}
    for f in doc["features"]:
        code = f["properties"].get("cldf:languageReference")
        if code not in LANGAREAS:
            continue
        title, tier1 = LANGAREAS[code]
        ident = f"langarea:{code}"
        g = prepare(shape(f["geometry"]), window)
        if g is None:
            notes.append(f"{ident}: falls outside the region — skipped")
            continue
        if touches_meridian(g):
            notes.append(f"{ident}: clipped at the antimeridian in the source, "
                         f"with no counterpart to weld — the area east of 180 "
                         f"is absent from Asher 2007, not lost here")
        found[ident] = {
            "id": ident, "kind": "langarea", "name": title,
            "family": f["properties"].get("family", ""),
            "glottocode": code, "tier1": tier1, "source": "asher2007",
            "_shape": reduce(g, TOLERANCE["langarea"], ident, notes),
            "_lines": [],
        }
    for code, (title, _t) in LANGAREAS.items():
        if f"langarea:{code}" not in found:
            notes.append(f"langarea:{code} ({title}): declared but not in the "
                         f"source — the glottocode may have moved")
    return found


def read_base(window, notes):
    """Natural Earth land and lakes, as one backdrop shape each.

    Returns the records and, beside them, the **unsimplified** prepared land, for
    `east_of_meridian` and `take_from_land` to cut from: a piece cut from the simplified
    layer would carry the hemisphere's 9 km of error.
    """
    out, raw_land = {}, None
    cut = box(*GRAFT)
    for layer in ("land", "lakes"):
        coarse, fine = (NATURALEARTH / f"ne_{scale}_{layer}.geojson"
                        for scale in ("50m", "10m"))
        missing = [p for p in (coarse, fine) if not p.exists()]
        if missing:
            notes.append(f"base:{layer}: {', '.join(map(str, missing))} missing — "
                         f"see SOURCES.md for where they come from")
            continue
        g50, g10 = (prepare(unary_union([shape(f["geometry"]) for f in
                                         json.loads(p.read_text())["features"]]),
                            window) for p in (coarse, fine))
        if g50 is None:
            continue
        ident = f"base:{layer}"
        inside = g10.intersection(cut) if g10 is not None else None
        outside = g50.difference(cut)
        if layer == "land":
            raw_land = unary_union([outside] + ([inside] if inside else []))
        parts = [reduce(outside, TOLERANCE["base"], ident, notes)]
        if inside is not None and not inside.is_empty:
            parts.append(reduce(inside, TOLERANCE["graft"], ident, notes))
        out[ident] = {"id": ident, "kind": "base", "name": layer,
                      "source": "naturalearth-50m, 10m in the graft box",
                      "_shape": unary_union(parts), "_lines": []}
    return out, raw_land


def east_of_meridian(land, seed, window, notes):
    """The Asian mainland east of 180, cut from Natural Earth by the declared rule.

    `land` is the prepared, unsimplified backdrop; `seed` is the Asher Chukchi polygon,
    used only to *identify* which land component is Asia. **None of the seed's geometry
    may survive into the result**, which sits under `base:` and claims nothing about who
    speaks what. Returns `None`, with a note, wherever the rule cannot be applied.
    """
    if land is None or seed is None:
        notes.append(f"{EAST_OF_MERIDIAN}: needs both base:land and "
                     f"{EAST_SEED}; one of them did not build — not emitted")
        return None
    parts = list(getattr(land, "geoms", [land]))
    touching = sorted((p for p in parts if p.intersects(seed)),
                      key=lambda g: g.area, reverse=True)
    if not touching:
        notes.append(f"{EAST_OF_MERIDIAN}: no land component touches "
                     f"{EAST_SEED}, so the Asian mainland cannot be identified "
                     f"— not emitted")
        return None
    # The largest, not the union: the Asher polygon also touches offshore islands (Ayon,
    # in Chaun Bay). The rest are reported; a large one means the coastline broke.
    mainland, rest = touching[0], touching[1:]
    if rest:
        notes.append(
            f"{EAST_OF_MERIDIAN}: {len(rest)} smaller land component(s) also "
            f"touch {EAST_SEED} (largest {max(p.area for p in rest):.3f} deg² "
            f"against the mainland's {mainland.area:.0f}) — islands inside the "
            f"speaker area, not the continent; excluded")
    east = polygonal(mainland.intersection(
        box(180.0, window[1], window[2], window[3])))
    if east is None or east.is_empty:
        notes.append(f"{EAST_OF_MERIDIAN}: the mainland component has nothing "
                     f"east of 180 — not emitted")
        return None
    return {
        "id": EAST_OF_MERIDIAN, "kind": "base",
        "name": "Chukotka east of the antimeridian",
        "source": "naturalearth-10m, inside the graft box",
        "rule": f"the land component intersecting {EAST_SEED}, clipped to "
                f"longitudes east of 180. Natural Earth land only — it says "
                f"nothing about who speaks what",
        "_shape": reduce(east, TOLERANCE["langarea"], EAST_OF_MERIDIAN, notes),
        "_lines": [],
    }


def read_gazetteer(window, notes):
    """The named Natural Earth 10m features `NE_GAZETTEER` declares. A declared name the
    layer does not carry is a **note**: the source may have re-spelled it, and an entity
    may point at the shape."""
    out = {}
    for fname, wanted in NE_GAZETTEER.items():
        path = NATURALEARTH / fname
        if not path.exists():
            notes.append(f"{fname} is missing — see SOURCES.md for where it "
                         f"comes from; {len(wanted)} shape(s) not built")
            continue
        doc = json.loads(path.read_text())
        seen = set()
        for f in doc["features"]:
            props = f["properties"]
            name = next((props[k] for k in NE_NAME_KEYS if props.get(k)), None)
            if name not in wanted:
                continue
            ident, title = wanted[name]
            g = prepare(shape(f["geometry"]), window)
            if g is None:
                notes.append(f"{ident}: falls outside the region — skipped")
                continue
            seen.add(name)
            kind = ident.partition(":")[0]
            out[ident] = {
                "id": ident, "kind": kind, "name": title,
                "ne_name": name, "featurecla": props.get("FEATURECLA")
                or props.get("featurecla") or "",
                "wikidata": props.get("WIKIDATAID") or props.get("wikidataid")
                or "",
                "source": "naturalearth-10m",
                "_shape": reduce(g, TOLERANCE["langarea"], ident, notes),
                "_lines": [],
            }
        for name, (ident, _t) in wanted.items():
            if name not in seen:
                notes.append(f"{ident}: {fname} has no feature named "
                             f"{name!r} — the source may have re-spelled it")
    return out


def read_traced(window, notes):
    """The shapes the editor drew, declared in `TRACED_SHAPES`.

    **Names are matched in NFD**, both sides: QGIS may hold a composed `č`, and the miss
    would be reported as a feature the file lacks. Otherwise as `read_gazetteer`.
    """
    out = {}
    for fname, wanted in TRACED_SHAPES.items():
        path = TRACED / fname
        if not path.exists():
            notes.append(f"{fname} is missing — see SOURCES.md; "
                         f"{len(wanted)} editor-traced shape(s) not built")
            continue
        want = {unicodedata.normalize("NFD", k): v for k, v in wanted.items()}
        doc = json.loads(path.read_text(encoding="utf-8"))
        seen = set()
        for f in doc["features"]:
            name = unicodedata.normalize(
                "NFD", str(f["properties"].get("name") or ""))
            if name not in want:
                continue
            ident, title, basis = want[name]
            g = prepare(shape(f["geometry"]), window)
            if g is None:
                notes.append(f"{ident}: falls outside the region — skipped")
                continue
            seen.add(name)
            out[ident] = {
                "id": ident, "kind": ident.partition(":")[0], "name": title,
                # The editor's own provenance cell, carried through verbatim.
                "attests": f["properties"].get("provenance") or "",
                "basis": basis, "source": "editor",
                "_shape": reduce(g, TOLERANCE["traced"], ident, notes),
                "_lines": [],
            }
        for name, (ident, _t, _b) in want.items():
            if name not in seen:
                notes.append(f"{ident}: {fname} carries no feature named "
                             f"{name!r} — the layer may have been re-saved "
                             f"without it")
    return out


# ------------------------------------------------------------ the emitter

def collection(rec) -> dict:
    """One shape as a minimal FeatureCollection.

    The shared properties are hoisted to the collection; a feature keeps only what varies
    across the file.
    """
    props = {k: v for k, v in rec.items()
             if not k.startswith("_")}
    feats = [{"type": "Feature", "properties": {"layer": rec["kind"]},
              "geometry": round_geo(mapping(rec["_shape"]))}]
    for geom, sorder in rec["_lines"]:
        feats.append({"type": "Feature",
                      "properties": {"layer": "rivers", "sorder": sorder},
                      "geometry": round_geo(mapping(geom))})
    return {"type": "FeatureCollection", "properties": props, "features": feats}


def relpath(ident: str) -> str:
    kind, _, name = ident.partition(":")
    return f"{kind}/{name}.json"


def compute_window():
    """The clip window: the extent of the watersheds, language areas and traced shapes,
    padded, and clamped to `REGION_MAX`.

    Computed from the raw sources before anything is clipped, so the window is never the
    reason one of them is missing.
    """
    bounds = []
    for path in sorted(WATERSHEDS.glob("*.geojson")):
        doc = json.loads(path.read_text())
        f = next(f for f in doc["features"]
                 if f["properties"]["layer"] == "watershed")
        bounds.append(extent(f["geometry"]))
    doc = json.loads(LANGUAGES.read_text())
    for f in doc["features"]:
        if f["properties"].get("cldf:languageReference") in LANGAREAS:
            bounds.append(extent(f["geometry"]))
    for fname, wanted in TRACED_SHAPES.items():
        path = TRACED / fname
        if not path.exists():
            continue
        want = {unicodedata.normalize("NFD", k) for k in wanted}
        for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
            if unicodedata.normalize(
                    "NFD", str(f["properties"].get("name") or "")) in want:
                bounds.append(extent(f["geometry"]))
    pad = 2.0
    return (max(REGION_MAX[0], min(b[0] for b in bounds) - pad),
            max(REGION_MAX[1], min(b[1] for b in bounds) - pad),
            min(REGION_MAX[2], max(b[2] for b in bounds) + pad),
            min(REGION_MAX[3], max(b[3] for b in bounds) + pad))


def extent(geo):
    """A geometry's bbox in the normalized longitude frame.

    **Every** longitude below `LON_BASE` is shifted, not only those in a shape that spans
    the meridian: Alaska spans nothing, and its raw −166 would drag the window's western
    edge 100 degrees out, where the clamp would hide it.
    """
    pts = list(coords(geo))
    xs = [x if x >= LON_BASE else x + 360.0 for x, _ in pts]
    ys = [y for _, y in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def take_from_land(shapes, raw_land, notes) -> None:
    """Re-cut the `LAND_INSTEAD` shapes out of the land layer, in place.

    `raw_land` is `read_base`'s *unsimplified* land, reduced here at the gazetteer's own
    tolerance. A table entry that replaces nothing is a note.
    """
    if raw_land is None:
        notes.append("no land layer: LAND_INSTEAD replaced nothing")
        return
    for ident, (w, s, e, n) in LAND_INSTEAD.items():
        rec = shapes.get(ident)
        if rec is None:
            notes.append(f"{ident}: named in LAND_INSTEAD but not built — "
                         f"nothing was replaced")
            continue
        cut = polygonal(raw_land.intersection(box(w, s, e, n)))
        if cut is None or cut.is_empty:
            notes.append(f"{ident}: LAND_INSTEAD box selects no land — kept the "
                         f"gazetteer polygon, seam and all")
            continue
        before = len(getattr(rec["_shape"], "geoms", [rec["_shape"]]))
        rec["_shape"] = reduce(cut, TOLERANCE["langarea"], ident, notes)
        after = len(getattr(rec["_shape"], "geoms", [rec["_shape"]]))
        rec["source"] = "naturalearth land"
        notes.append(f"{ident}: taken from the land layer instead of the 10m "
                     f"gazetteer — {before} ring(s) to {after}, the gazetteer's "
                     f"cut leaving the island pinched at the antimeridian")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commit", action="store_true",
                    help="write edition/geo/; without it, report and write nothing")
    a = ap.parse_args(argv)

    notes: list[str] = []

    window = compute_window()
    print(f"region  {window[0]:.1f}E {window[1]:.1f}N .. "
          f"{window[2]:.1f}E {window[3]:.1f}N  (longitudes normalized into "
          f"[{LON_BASE:.0f}, {LON_BASE + 360:.0f}); >180 is west of the "
          f"antimeridian)\n")

    shapes = {}
    base, raw_land = read_base(window, notes)
    shapes.update(base)
    shapes.update(read_watersheds(window, notes))
    langareas = read_langareas(window, notes)
    shapes.update(langareas)
    shapes.update(read_gazetteer(window, notes))
    shapes.update(read_traced(window, notes))
    take_from_land(shapes, raw_land, notes)
    # After the language areas: the rule reads one to identify which land is Asia.
    seed = langareas.get(EAST_SEED, {}).get("_shape")
    east = east_of_meridian(raw_land, seed, window, notes)
    if east:
        shapes[EAST_OF_MERIDIAN] = east

    index = {"window": list(window), "lon_base": LON_BASE,
             "absent": ABSENT, "shapes": []}
    total = 0
    print(f"{'id':34} {'pts':>7} {'bytes':>8}  detail")
    for ident, rec in sorted(shapes.items()):
        doc = collection(rec)
        text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False)
        pts = sum(len(list(coords(f["geometry"]))) for f in doc["features"])
        total += len(text.encode())
        row = dict(doc["properties"])
        row["file"] = relpath(ident)
        row["points"] = pts
        row["bounds"] = [round(v, 3) for v in rec["_shape"].bounds]
        index["shapes"].append(row)
        detail = (f"{rec['rivers_kept']}/{rec['rivers_total']} rivers "
                  f"(sorder>={rec['sorder_floor']})" if rec["kind"] == "watershed"
                  else rec.get("family", "") or rec["name"])
        print(f"{ident:34} {pts:>7} {len(text.encode()):>8}  {detail}")
        if a.commit:
            p = OUT / relpath(ident)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text + "\n", encoding="utf-8")

    idx = json.dumps(index, indent=1, ensure_ascii=False)
    print(f"\n{len(shapes)} shapes, {total / 1024:.0f} KB "
          f"+ {len(idx.encode()) / 1024:.0f} KB index")

    # A shape whose source file was renamed leaves its old output behind, tracked and
    # invisible, since `index.json` is rebuilt from `shapes`.
    want = {OUT / relpath(i) for i in shapes}
    stale = sorted(p for p in OUT.rglob("*.json")
                   if p.name != "index.json" and p not in want)
    for p in stale:
        print(f"  stale: {p.relative_to(OUT)}"
              + ("  removed" if a.commit else "  (--commit removes)"))

    if a.commit:
        (OUT / "index.json").write_text(idx + "\n", encoding="utf-8")
        for p in stale:
            p.unlink()

    if notes:
        print("\nnotes:")
        for n in notes:
            print(f"  {n}")
    print("\nwrote edition/geo/" if a.commit else "\nreport only; --commit writes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
