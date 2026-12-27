#!/usr/bin/env python3
"""Propose gazetteer identities for unlocated entities, and derive `geo:` from
the ones a human has adopted.

**Two sources, because neither has what the other has.** Wikidata is live, rich and
uneven. **GeoNames** is a flat file, offline, and carries the small Siberian features the
book is full of, *abandoned* settlements included, each with a typed feature code and
alternate names in Russian.

**Two verbs, so that no coordinate is a search engine's first result.** `propose` reports
candidates and writes nothing; a human writes the `link: wikidata:Q…` or
`link: geonames:…` they believe; `fill` derives the point from that link alone. The
authored fact is the *identity*.

**Geometry is the second witness.** A name match alone would adopt King Island,
*Tasmania*, for `King I.`. Every candidate is tested against the shapes `edition/geo/`
holds: is it in the edition's window, inside the shape of the entity's own `within:`
parent, and which store shapes contain it at all.

**It never gates and it never adopts.** `fill` needs `--commit`, and will not overwrite
an existing `geo:` without `--replace`: a point a human read off a chart outranks one a
query returned. Over an already-located entry it is an audit, reporting the kilometres
between the entry's point and the gazetteer's. Rows are marked `+` would write, `~` would
replace, `=` compared only.

These are outside sources, so this is a `tools/` script and not a harness verb: the
harness is offline and deterministic over what is committed.

    tools/gazetteer.py --build-window              cut RU/US dumps to the window
    tools/gazetteer.py propose --unlocated         73 entries, seconds
    tools/gazetteer.py propose place:cape-navarin  small runs also prefix-search
    tools/gazetteer.py fill --all                  audit + what would be written
    tools/gazetteer.py fill --all --commit
"""
from __future__ import annotations

import argparse
import math
import sys
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import geo  # noqa: E402
from harness.entities import load  # noqa: E402

API = "https://www.wikidata.org/w/api.php"

#: Wikimedia asks every client to identify itself: the project and its purpose,
#: no personal contact — that is the user's to add if they want to be reachable.
UA = "plektron/0.1 (Bogoras, The Chukchee: annotated digital edition)"

GEO_CLASSES = ("place", "land", "water", "river")

#: Words in a Wikidata description that agree with an entity's class. This tells apart
#: what no coordinate test can: `Хатырка` is a village and the river it stands on.
#:
#: A miss is not a rejection. Descriptions are free text, so an unmatched candidate is
#: ranked below a matched one and still printed.
CLASS_WORDS = {
    "place": ("settlement", "village", "town", "city", "locality", "cape",
              "fort", "populated place", "human settlement", "headland"),
    "land": ("island", "peninsula", "range", "mountain", "upland", "plateau",
             "region", "district", "lowland", "hill", "archipelago", "massif"),
    "water": ("bay", "sea", "gulf", "strait", "sound", "lake", "ocean",
              "lagoon", "inlet", "fjord"),
    "river": ("river", "stream", "tributary", "creek", "watercourse"),
}

#: **An unauthenticated sweep gets 429'd**, and a throttle must never read as "no
#: candidate carries a coordinate". The pause (seconds, before the next call) avoids it
#: and the retry recovers, at the pace the server's `Retry-After` sets.
_RETRY = Retry(total=5, backoff_factor=1.5,
               status_forcelist=(429, 500, 502, 503, 504),
               allowed_methods=("GET",), respect_retry_after_header=True)
PAUSE = 0.25

SESSION = requests.Session()
SESSION.headers["User-Agent"] = UA
SESSION.mount("https://", HTTPAdapter(max_retries=_RETRY))


#: **Never send `maxlag`.** It is a write-side courtesy, and the lag it reports is the
#: Query Service's, routinely half a minute, so it refuses reads that would be correct.
def _get(params: dict, api: str = API) -> dict:
    """One API call, paced. `api` is Wikidata's unless a caller names another
    MediaWiki — `entity_images.py` asks Commons, under the same courtesy."""
    r = SESSION.get(api, params={**params, "format": "json"}, timeout=30)
    r.raise_for_status()
    time.sleep(PAUSE)
    got = r.json()
    if "error" in got:
        raise RuntimeError(got["error"].get("info", got["error"]))
    return got


SPARQL = "https://query.wikidata.org/sparql"

#: Every name in the sweep, asked in one query instead of one call each: the per-name
#: search API, asked three hundred times, takes a hard `429` with no `Retry-After`.
#:
#: Matched against labels *and* aliases, so the store's Russian aliases find what its
#: Tier-1 forms never will. Only items with a `P625` (coordinate) come back. **Exact
#: match**: `wbsearchentities` does prefixes and finds `Тиличики` from `Тилечик`; this
#: does not, so a miss here is not an absence.
_SPARQL_Q = """
SELECT ?item ?name ?coord ?desc ?article WHERE {
  VALUES ?name { %s }
  ?item rdfs:label|skos:altLabel ?name .
  ?item wdt:P625 ?coord .
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
  OPTIONAL {
    ?article schema:about ?item ;
             schema:isPartOf <https://en.wikipedia.org/> .
  }
}
"""


def sparql_names(names: list[str]) -> dict[str, list[dict]]:
    """`{searched name: [candidate, …]}` for every name at once, in one query, since a
    call per name is rate-limited (`_SPARQL_Q`). Rows must keep the keys of `entities()`
    that `run_propose` reads."""
    if not names:
        return {}
    values = " ".join(f'"{n}"@{lg}' for n, lg in
                      {(n, "ru" if any("Ѐ" <= c <= "ӿ" for c in n) else "en")
                       for n in names})
    # **POSTed**: as a GET, a sweep of the whole store dies on `414 URI Too Long`.
    r = SESSION.post(SPARQL, data={"query": _SPARQL_Q % values},
                     headers={"Accept": "application/sparql-results+json"},
                     timeout=120)
    r.raise_for_status()
    out: dict[str, list[dict]] = {}
    for b in r.json()["results"]["bindings"]:
        lat, lon = _wkt(b["coord"]["value"])
        if lat is None:
            continue
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        name = b["name"]["value"]
        row = {"qid": qid, "label": name,
               "desc": b.get("desc", {}).get("value", ""),
               "geo": (lat, lon),
               "enwiki": (b.get("article", {}).get("value", "")
                          .rsplit("/", 1)[-1].replace("_", " "))}
        bucket = out.setdefault(name, [])
        if not any(x["qid"] == qid for x in bucket):
            bucket.append(row)
    return out


def _wkt(v: str):
    """`Point(lon lat)` → `(lat, lon)`. Anything else is not a coordinate."""
    if not v.startswith("Point("):
        return None, None
    try:
        lon, lat = v[6:].rstrip(")").split()
        return float(lat), float(lon)
    except ValueError:
        return None, None


# --------------------------------------------------------------- GeoNames

GEONAMES = Path(__file__).resolve().parent.parent / "scratch" / "geonames"
WINDOW_TSV = "window.tsv"

#: GeoNames feature codes, grouped by the entity class each answers. A controlled
#: vocabulary, so agreement or disagreement here means more than a hit or miss of
#: `CLASS_WORDS` in free text.
#:
#: `CAPE` and `PT` sit under `place:` on purpose: a headland is a point on the ground,
#: which is what this edition's `place:` means.
FCODES = {
    "place": {"PPL", "PPLA", "PPLA2", "PPLA3", "PPLA4", "PPLC", "PPLF",
              "PPLG", "PPLL", "PPLQ", "PPLR", "PPLS", "PPLW", "PPLX",
              "STLMT", "CAPE", "PT", "FRM", "MSTY", "MN", "RUIN"},
    # `ADM*` is here because an administrative division is an *area* (`land:chukotka`
    # is the okrug); `PPLA2` is the settlement that administers one, a `place:`.
    "land":  {"ISL", "ISLS", "ISLET", "PEN", "MT", "MTS", "HLL", "HLLS",
              "PLN", "PLAT", "UPLD", "RGN", "AREA", "VAL", "CNYN", "RDGE",
              "RVN", "GRAZ", "FRST", "ADM1", "ADM2", "ADM3", "ADM4", "PCLI"},
    "water": {"BAY", "BAYS", "GULF", "SD", "STRT", "LK", "LKS", "SEA",
              "OCN", "LGN", "COVE", "INLT", "ESTY", "CHN", "FJD", "LKO"},
    "river": {"STM", "STMS", "STMI", "STMX", "STMB", "STMD", "STMC", "STMA"},
}


#: The 1918 Russian orthographic reform, as a character fold: Bogoras prints
#: `Пусторѣцкъ` and every modern gazetteer `Пусторецк`. `_fold` drops the terminal hard
#: sign separately, since ъ is still a letter mid-word (`объ-`).
PREREFORM = str.maketrans({"ѣ": "е", "і": "и", "ѳ": "ф", "ѵ": "и", "ѧ": "я"})

#: Generic terms, stripped to leave the part of a name that identifies: `Tkachen Bay`
#: here is `Bukhta Tkachen` in the gazetteer.
GENERICS = {
    "bay", "bays", "gulf", "sound", "strait", "lake", "river", "cape", "mount",
    "mountain", "mountains", "island", "islands", "isle", "hills", "range",
    "sea", "inlet", "cove", "lagoon", "creek", "point", "fort", "st", "the",
    "bukhta", "zaliv", "guba", "mys", "ozero", "reka", "gora", "gory", "ostrov",
    "ostrova", "proliv", "khrebet", "more", "poluostrov", "selo", "urochishche",
    "бухта", "залив", "губа", "мыс", "озеро", "река", "гора", "горы", "остров",
    "острова", "пролив", "хребет", "море", "полуостров", "село",
}


#: A generic term in the entry's *own* name, and the feature code it implies: `Cape
#: Nome` is a headland and a settlement 4 km from it, both `place:`. Used only to break a
#: tie, never to reject: plenty of features are named `Mount X` and coded otherwise.
IMPLIED = {
    "cape": "CAPE", "mys": "CAPE",
    "mount": "MT", "gora": "MT",
    "lake": "LK", "ozero": "LK",
    "bay": "BAY", "bukhta": "BAY", "zaliv": "BAY", "guba": "BAY",
    "island": "ISL", "ostrov": "ISL",
    "river": "STM", "reka": "STM",
}


def _implied(names) -> str:
    """The feature code an entry's own names imply, if they agree on one."""
    got = {IMPLIED[w] for n in names for w in _fold(n).split() if w in IMPLIED}
    return got.pop() if len(got) == 1 else ""


def _fold(s: str) -> str:
    """The match key: NFD, casefolded, pre-reform folded, accents and punctuation
    dropped."""
    s = unicodedata.normalize("NFD", str(s)).casefold().translate(PREREFORM)
    s = "".join(c for c in s
                if not unicodedata.combining(c) and (c.isalnum() or c == " "))
    # Terminal hard sign, per the reform. Word-final only: mid-word ъ survived it.
    return " ".join(w.rstrip("ъ") or w for w in s.split()).strip()


def _specific(key: str) -> str:
    """What is left of a folded name once the generic terms are taken off.

    Empty under four characters: `Big River` would reduce to `big` and match half of
    Siberia. This is a *secondary* key; the full name always indexes as well.
    """
    rest = [w for w in key.split() if w not in GENERICS]
    out = " ".join(rest)
    return out if len(out) >= 4 and rest else ""


@lru_cache(maxsize=1)
def geonames_index(root: str = ".") -> dict[str, list[dict]]:
    """`{folded name: [row, …]}` over the window file, every alternate included.

    The primary name is a romanization (`Zaliv Lavrentiya`) no entry spells that way; the
    Russian the editor keyed is among the alternates, column 4.
    """
    p = Path(root) / GEONAMES / WINDOW_TSV
    if not p.exists():
        return {}
    idx: dict[str, list[dict]] = {}
    with p.open(encoding="utf-8") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) < 8:
                continue
            try:
                lat, lon = float(f[4]), float(f[5])
            except ValueError:
                continue
            row = {"qid": f[0], "label": f[1], "geo": (lat, lon),
                   "desc": f"{f[7]} ({f[6]})", "fcode": f[7],
                   "enwiki": "", "src": "geonames"}
            names = {f[1], f[2], *(f[3].split(",") if len(f) > 3 else ())}
            keys = set()
            for n in names:
                k = _fold(n)
                if not k:
                    continue
                keys.add(k)
                # Under the specific part too, so `Bukhta Tkachen` is reachable from
                # `Tkachen Bay`.
                if sp := _specific(k):
                    keys.add(sp)
            for k in keys:
                idx.setdefault(k, []).append(row)
    return idx


def geonames_names(terms: list[str], root: str = ".") -> dict[str, list[dict]]:
    """`{searched name: [candidate, …]}`, same row shape as the SPARQL path."""
    idx = geonames_index(root)
    out: dict[str, list[dict]] = {}
    for t in terms:
        k = _fold(t)
        got, seen = [], set()
        for key in (k, _specific(k)):
            for r in idx.get(key, []) if key else ():
                if r["qid"] not in seen:
                    seen.add(r["qid"])
                    got.append(r)
        if got:
            out[t] = got
    return out


def build_window(root: str = ".") -> int:
    """Cut the country dumps down to this edition's window, once: small enough (155 k
    rows) to index on every run. Exit code 2 when there are no dumps."""
    d = Path(root) / GEONAMES
    dumps = sorted(d.glob("*.txt"))
    dumps = [p for p in dumps if p.name != "readme.txt"]
    if not dumps:
        print(f"no country dumps in {d} — download RU.zip and US.zip from "
              f"https://download.geonames.org/export/dump/ and unzip them there",
              file=sys.stderr)
        return 2
    w, s, e, n = 79.0, 39.5, -142.0, 77.0
    kept = total = 0
    with (d / WINDOW_TSV).open("w", encoding="utf-8") as out_fh:
        for p in dumps:
            with p.open(encoding="utf-8") as fh:
                for line in fh:
                    total += 1
                    f = line.split("\t")
                    if len(f) < 9:
                        continue
                    try:
                        lat, lon = float(f[4]), float(f[5])
                    except ValueError:
                        continue
                    if not (s <= lat <= n and (lon >= w or lon <= e)):
                        continue
                    out_fh.write("\t".join(f[:9]) + "\n")
                    kept += 1
    print(f"{total} rows in {len(dumps)} dump(s) → {kept} in the window, "
          f"{d / WINDOW_TSV}")
    return 0


def search(term: str, lang: str = "en", limit: int = 6) -> list[str]:
    """QIDs matching `term`, best first. Names only — no coordinates yet."""
    try:
        r = _get({"action": "wbsearchentities", "search": term,
                  "language": lang, "uselang": lang, "type": "item",
                  "limit": limit})
    except Exception as e:                                # noqa: BLE001
        print(f"  ! search {term!r} ({lang}): {e}", file=sys.stderr)
        return []
    return [h["id"] for h in r.get("search", [])]


def entities(qids: list[str]) -> dict:
    """Label, description, coordinate, en-wiki title and P18 images for each QID.

    `p18` is every image claim as `(rank, file)`; choosing among them is
    `entity_images.py`'s. Batched fifty at a time, the API's own limit.
    """
    out: dict[str, dict] = {}
    for i in range(0, len(qids), 50):
        chunk = qids[i:i + 50]
        try:
            r = _get({"action": "wbgetentities", "ids": "|".join(chunk),
                      "props": "labels|descriptions|claims|sitelinks",
                      "languages": "en|ru", "sitefilter": "enwiki"})
        except Exception as e:                            # noqa: BLE001
            # **A failed chunk is recorded, not skipped**, or a dead request would read as
            # an item with no P625.
            print(f"  ! fetch {chunk[0]}…: {e}", file=sys.stderr)
            for q in chunk:
                out[q] = {"qid": q, "failed": str(e), "geo": None,
                          "label": "", "desc": "", "enwiki": "", "p18": []}
            continue
        for qid, ent in (r.get("entities") or {}).items():
            if "missing" in ent:
                continue
            coord = None
            for c in (ent.get("claims") or {}).get("P625", []):
                v = (c.get("mainsnak") or {}).get("datavalue", {}).get("value")
                if v:
                    coord = (v["latitude"], v["longitude"])
                    break
            labels, descs = ent.get("labels") or {}, ent.get("descriptions") or {}
            out[qid] = {
                "qid": qid,
                "label": (labels.get("en") or labels.get("ru") or {}).get("value", ""),
                "desc": (descs.get("en") or descs.get("ru") or {}).get("value", ""),
                "geo": coord,
                "enwiki": ((ent.get("sitelinks") or {})
                           .get("enwiki") or {}).get("title", ""),
                "p18": [(c.get("rank", "normal"),
                         c["mainsnak"]["datavalue"]["value"])
                        for c in (ent.get("claims") or {}).get("P18", [])
                        if (c.get("mainsnak") or {}).get("datavalue")],
            }
    return out


# ------------------------------------------------------------------ geometry


#: Mean Earth radius. A sphere is right to well under a kilometre at this
#: latitude, and the question here is "same village or not", not geodesy.
EARTH_KM = 6371.0


def _own_mark(cls: str, km: float) -> str:
    """How to read a gap between the entry's `geo:` and a candidate's.

    **It is a finding for a `place:` and noise for anything else.** A place *is* its
    coordinate; a `land:`, `water:` or `river:` point is a nominal centre, somebody's idea
    of the middle of a peninsula. So the row says which.
    """
    return (f"{km} km from the entry's own point" if cls == "place"
            else f"{km} km from the entry's nominal centre (not a finding)")


def _km(a, b) -> float:
    """Great-circle kilometres between two `(lat, lon)` pairs. Haversine on the raw
    longitudes needs no antimeridian handling: the difference enters as `sin(dlon/2)²`."""
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_KM * math.asin(min(1.0, math.sqrt(h)))


def _parent_shape(ident: str, store: dict):
    """What a candidate coordinate should fall inside: `(area, frame)`, at most one set.

    Walks up the `within:` chain, because the immediate parent is very often shapeless
    (nobody draws Chukotka). **A `frame:` is taken where no ancestor has a shape**, which
    is most of the region the edition is about; without it `place:kamenskoye` matched a
    Kamenskoye 3,000 km away in Tomsk oblast. A box is the weaker witness, so the row
    says which was used.
    """
    seen, at = set(), store.get(ident, {}).get("within", "")
    frame = None
    while at and at not in seen:
        seen.add(at)
        rec = store.get(at)
        if rec is None:
            break
        shapes = geo.geo_shapes(rec) if "geo" in rec else []
        if shapes:
            # The first, where an ancestor names several: a candidate outside it is not
            # thereby wrong, and the row names which was tested.
            return shapes[0], None
        if frame is None and rec.get("frame"):
            frame = (at, rec["frame"])
        at = rec.get("within", "")
    return "", frame


def _tests(pt, store: dict, root: Path, ident: str, idx: dict,
           docs: dict) -> dict:
    """What the store's geometry says about one candidate coordinate.

    Four answers, kept apart. `in_window` is the coarse filter. `parent` tests the
    entity's own authored `within:` chain, with `parent_out` the distance outside it in
    degrees (0 is inside). `inside` is every store shape the point falls in, which can
    suggest a `within:`. `own_km` is the distance from the entry's own point, where it
    has one: that point was read off a chart, which shares no ancestor with the
    gazetteer, so a kilometre corroborates and a hundred says one is a different place.

    **`own_km` is kilometres, not degrees**: at 65°N a degree of longitude is 47 km and
    one of latitude 111.
    """
    lat, lon = pt
    slon = geo._shifted(lon, idx)
    w, s, e, n = idx["window"]
    # Through the accessor: `geo:` is a list of typed members, not one `(lat, lon)`.
    pts = geo.geo_points(store.get(ident) or {"geo": []})
    own = pts[0] if pts else None
    got = {"in_window": bool(s <= lat <= n and w <= slon <= e),
           "parent": "", "parent_out": None, "inside": [],
           "own_km": round(_km(own, pt), 1) if own else None}

    def doc(i):
        if i not in docs:
            docs[i] = geo.shape(i, root)
        return docs[i]

    area, frame = _parent_shape(ident, store)
    if area:
        d = doc(area)
        if d:
            got["parent"] = area
            if geo.in_shape((slon, lat), d):
                got["parent_out"] = 0.0
            else:
                got["parent_out"] = round(geo.distance_to((slon, lat), d), 3)
    elif frame:
        # `frame:` is authored in the store's shifted longitudes already.
        who, (fw, fs, fe, fn) = frame
        got["parent"] = f"{who} (frame)"
        got["parent_out"] = 0.0 if (fs <= lat <= fn and fw <= slon <= fe) else \
            round(max(fs - lat, lat - fn, fw - slon, slon - fe), 3)

    for i, row in sorted(idx["shapes"].items()):
        # The parent has its own, stronger mark and is not listed again here.
        if i == area or row.get("kind") == "base":
            continue
        b = row.get("bounds")
        if b and not (b[0] - 0.2 <= slon <= b[2] + 0.2
                      and b[1] - 0.2 <= lat <= b[3] + 0.2):
            continue
        d = doc(i)
        if d and geo.in_shape((slon, lat), d):
            got["inside"].append(i)
    return got


# ------------------------------------------------------------------- actions


def _terms(rec: dict) -> list[tuple[str, str]]:
    """`(term, language)` to search on, canonical first.

    Both scripts, because the Russian alias is often the *only* modern identification the
    store holds. Tier-1 forms are searched too, and are expected to miss.
    """
    out = [(rec["canonical"], "en")]
    for a in rec["aliases"]:
        lang = "ru" if any("Ѐ" <= c <= "ӿ" for c in a["form"]) else "en"
        out.append((a["form"], lang))
    seen, uniq = set(), []
    for t, lg in out:
        if t and t not in seen:
            seen.add(t)
            uniq.append((t, lg))
    return uniq


def run_propose(a) -> int:
    root = Path(a.root)
    store = load(root)
    idx = geo.index(root)
    docs: dict = {}

    if a.unlocated:
        idents = sorted(i for i, r in store.items()
                        if r["class"] in GEO_CLASSES
                        and not (r["geo"] or r["frame"]))
    else:
        idents = list(a.idents)
    if not idents:
        print("nothing to propose for", file=sys.stderr)
        return 2

    # **Which lookups ran is printed**, because "no candidates" means something different
    # under each. SPARQL matches labels and aliases exactly; the per-name API matches
    # prefixes ("Kolyuchin" reaches "Kolyuchin Island") but takes a hard 429 somewhere
    # past a hundred names, so it runs only on a small run.
    wanted = {i: _terms(store[i])[:a.terms] for i in idents if i in store}
    all_terms = [t for ts in wanted.values() for t, _lg in ts]
    use_api = len(idents) <= a.api_limit
    want_wd = a.source in ("wikidata", "both")
    want_gn = a.source in ("geonames", "both")

    gn = geonames_index(a.root) if want_gn else {}
    lookups = []
    if want_gn:
        lookups.append(f"GeoNames ({len(gn)} indexed names)" if gn
                       else "GeoNames MISSING — run --build-window")
    if want_wd:
        lookups.append("SPARQL exact label/alias match")
        if use_api:
            lookups.append("per-name prefix search")
    print(f"# {len(idents)} entit(ies), against the window "
          f"{' '.join(f'{v:g}' for v in idx['window'])}")
    print(f"# lookup: {' + '.join(lookups)}"
          + ("" if use_api or not want_wd else
             f" (over {a.api_limit} entries the prefix search is rate-limited; "
             f"name them explicitly for that)"))

    pool: dict[str, list[dict]] = {}
    if want_gn:
        pool = {k: list(v) for k, v in geonames_names(all_terms, a.root).items()}
    if want_wd:
        try:
            for k, v in sparql_names(all_terms).items():
                pool.setdefault(k, []).extend(v)
        except Exception as e:                                # noqa: BLE001
            print(f"  ! SPARQL: {e}", file=sys.stderr)
    print()

    for ident in idents:
        rec = store.get(ident)
        if rec is None:
            print(f"{ident}\n  ! no such entity\n")
            continue
        rows = {}
        for term, _lang in wanted.get(ident, []):
            for r in pool.get(term, []):
                rows.setdefault(f"{r.get('src', 'wikidata')}:{r['qid']}", r)
        if want_wd and use_api:
            for term, lang in wanted.get(ident, []):
                for q in search(term, lang):
                    if f"wikidata:{q}" not in rows:
                        rows[f"wikidata:{q}"] = None
            missing = [k.partition(":")[2] for k, v in rows.items() if v is None]
            got = entities(missing)
            for k in list(rows):
                if rows[k] is None:
                    rows[k] = got.get(k.partition(":")[2])
            rows = {k: v for k, v in rows.items() if v}

        if not a.pairs_only:
            print(f"{ident} — {rec['canonical']}"
                  + (f"   within: {rec['within']}" if rec["within"] else ""))
        cands = [(r, _tests(r["geo"], store, root, ident, idx, docs))
                 for r in rows.values() if r["geo"]]
        if not cands:
            if not a.pairs_only:
                print("  (no candidate carries a coordinate)\n")
            continue
        # `class_match` is typed for GeoNames and a grep over free text for Wikidata, where
        # a miss means much less; the row says `(typed)` for the first.
        words = CLASS_WORDS.get(rec["class"], ())
        codes = FCODES.get(rec["class"], set())
        mine = {_fold(t) for t, _lg in wanted.get(ident, [])}
        implied = _implied(t for t, _lg in wanted.get(ident, []))
        for r, t in cands:
            t["implied"] = bool(implied) and r.get("fcode") == implied
            if r.get("fcode"):
                t["class_match"] = r["fcode"] in codes
            else:
                blob = f"{r['desc']} {r['label']}".lower()
                t["class_match"] = any(w in blob for w in words)
            # A match on an alternate name ranks lower: `Ust'-Penzhino` carries
            # "Kamenskoye" as a former name, 30 km from the actual Kamenskoye.
            t["label_exact"] = _fold(r["label"]) in mine
        # In-window first, then nearest the entry's own point where it has one, which is
        # stronger evidence than any description or containment test.
        cands.sort(key=lambda rt: (not rt[1]["in_window"],
                                   rt[1]["own_km"] if rt[1]["own_km"] is not None
                                   else 0,
                                   not rt[1]["class_match"],
                                   not rt[1]["label_exact"],
                                   not rt[1]["implied"],
                                   rt[1]["parent_out"] if rt[1]["parent"] else 9e9,
                                   -len(rt[1]["inside"])))
        # Everything in the window, or, where nothing is, the best single row, so the
        # entry does not read as having no results.
        shown = ([rt for rt in cands if rt[1]["in_window"]] or cands[:1]
                 if not a.all_candidates else cands)
        hidden = len(cands) - len(shown)

        # **A worklist for a human to read, edit and hand to `identify.py set`.** A
        # candidate qualifies when the entry's own point and the gazetteer's agree to
        # within `--near` kilometres *and* it reads as the entry's class: two witnesses,
        # neither of them the name searched. An entry with no point has no second witness
        # and is never listed, however good its one candidate looks.
        if a.pairs_only:
            for r, t in shown:
                if (t["own_km"] is not None and t["own_km"] <= a.near
                        and t["class_match"] and t["in_window"]
                        and r.get("src", "wikidata") == "wikidata"):
                    print(f"{ident}={r['qid']}  # {r['label'][:28]} — "
                          f"{t['own_km']} km from the entry's own point")
                    break
            continue
        for r, t in shown:
            lat, lon = r["geo"]
            marks = []
            if not t["in_window"]:
                marks.append("OUTSIDE WINDOW")
            if t["own_km"] is not None:
                marks.append(_own_mark(rec["class"], t["own_km"]))
            typed = " (typed)" if r.get("fcode") else ""
            marks.append(f"reads as {rec['class']}:{typed}" if t["class_match"]
                         else f"NOT a {rec['class']}:{typed}")
            if not t["label_exact"]:
                marks.append("matched on an alternate name")
            if t["parent"]:
                marks.append("in " + t["parent"] if t["parent_out"] == 0
                             else f"{t['parent_out']}° from {t['parent']}")
            if t["inside"]:
                marks.append("inside " + " ".join(t["inside"]))
            src = r.get("src", "wikidata")
            print(f"  {src[:2]}/{r['qid']:<11} {lat:>9.4f} {lon:>10.4f}  "
                  f"{r['label'][:30]:30}  {r['desc'][:40]}")
            print(f"  {'':14} {'':>9} {'':>10}  {'; '.join(marks) or '—'}")
            # The identity line prints whether or not there is an article: it is the one
            # `fill` reads.
            wp = (f"link: wikipedia:{r['enwiki'].replace(' ', '_')}  "
                  if r["enwiki"] else "")
            print(f"  {'':14} {wp}link: {src}:{r['qid']}")
        if hidden:
            print(f"  {'':10} ({hidden} further candidate(s) outside the "
                  f"window, hidden — --all-candidates shows them)")
        print()
    print("report only — nothing was written. Author the `link:` lines you "
          "believe, then `tools/gazetteer.py fill --all --commit`.")
    return 0


def run_fill(a) -> int:
    """`geo:` derived from an authored `link:`, and from nothing else.

    Where an entry carries both identities `wikidata:` wins, as the one a human is likelier
    to have looked at; the row prints which was used.
    """
    from harness.cli._entity import _set_field

    root = Path(a.root)
    store = load(root)
    idents = (sorted(i for i, r in store.items() if r["class"] in GEO_CLASSES)
              if a.all else list(a.idents))
    gn = geonames_index(a.root)

    todo = []
    for ident in idents:
        rec = store.get(ident)
        if rec is None:
            print(f"{ident}: no such entity", file=sys.stderr)
            continue
        ids = {v.partition(":")[0]: v.partition(":")[2] for v in rec["links"]}
        src = ("wikidata" if "wikidata" in ids
               else "geonames" if "geonames" in ids else "")
        if not src:
            continue
        # An entry that is already located is looked up anyway and compared; whether it
        # is written to is `settled`'s, below.
        todo.append((ident, rec, f"{src}:{ids[src]}"))

    if not todo:
        print("nothing to fill")
        return 0

    rows = entities([q.partition(":")[2] for _i, _r, q in todo
                     if q.startswith("wikidata:")])
    for r in {x["qid"]: x for v in gn.values() for x in v}.values():
        rows.setdefault(f"gn:{r['qid']}", r)
    idx = geo.index(root)
    kids = geo.children(store)
    docs: dict = {}
    wrote = held = 0
    for ident, rec, key in todo:
        src, _, qid = key.partition(":")
        got = rows.get(qid) if src == "wikidata" else rows.get(f"gn:{qid}")
        if got and got.get("failed"):
            print(f"! {ident:30} {key:20} LOOKUP FAILED — {got['failed'][:60]}")
            continue
        if not got or not got["geo"]:
            print(f"  {ident:30} {key:20} no coordinate on the record")
            continue
        lat, lon = got["geo"]
        t = _tests(got["geo"], store, root, ident, idx, docs)
        note = []
        if not t["in_window"]:
            note.append("OUTSIDE WINDOW")
        if t["own_km"] is not None:
            note.append(_own_mark(rec["class"], t["own_km"]))
        if t["parent"]:
            note.append("in " + t["parent"] if t["parent_out"] == 0
                        else f"{t['parent_out']}° from {t['parent']}")
        # **Anything the entry already says about where it is settles it**, and it is
        # compared, not written to, without `--replace`. A point is what this tool would
        # write. A shape or a transcluded extent is stronger than a nominal centre
        # (`geo.extent_of` prefers it). A `frame:` is an editor's choice of a box over a
        # point (`water:bering-strait`). And a container is framed by its located members:
        # a point on Chukotka would swap a map of the region for a dot.
        framed_by_kids = (not rec["geo"]
                          and any(geo.located(k, store, root)
                                  for k in kids.get(ident, [])))
        held_by = ("geo:" if geo.geo_points(rec)
                   else "area:" if geo.geo_shapes(rec)
                   else "members:" if geo.geo_refs(rec)
                   else "frame:" if rec["frame"]
                   else "members" if framed_by_kids else "")
        settled = bool(held_by) and not a.replace
        act = "=" if settled else "~" if held_by else "+"
        if held_by == "members":
            note.append("framed by its located members")
        elif held_by and held_by != "geo:":
            note.append(f"the entry already carries a {held_by}")
        print(f"{act} {ident:30} {key:20} {lat:>9.4f} {lon:>10.4f}  "
              f"{'; '.join(note) or '—'}")
        if settled:
            held += 1
            continue
        if a.commit:
            p = Path(rec["path"])
            text = _set_field(p.read_text(encoding="utf-8"), "geo",
                              f"{lat:g} {lon:g}")
            from harness.entities import parse
            parse(text, where=str(p), root=root)
            p.write_text(text, encoding="utf-8")
            wrote += 1

    print("\n+ would be written   ~ would replace an existing point   "
          "= compared only")
    print(f"{held} already located and left alone (--replace overwrites)"
          if held else "")
    print(f"{wrote} written" if a.commit else "report only; --commit writes")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="repo root (default .)")
    ap.add_argument("--build-window", action="store_true",
                    help="cut scratch/geonames/*.txt down to the edition's "
                         "window and stop. Run once after downloading RU.zip "
                         "and US.zip from download.geonames.org")
    sub = ap.add_subparsers(dest="action", required=not any(
        x == "--build-window" for x in sys.argv))

    p = sub.add_parser("propose", help="candidate identities, tested against "
                                       "the shapes the store already holds")
    p.add_argument("idents", nargs="*")
    p.add_argument("--source", choices=("both", "wikidata", "geonames"),
                   default="both",
                   help="which gazetteer to ask (default both). GeoNames is "
                        "offline, typed and strong on small Siberian features; "
                        "Wikidata is live, richer, and knows what is a river "
                        "and what is the village on it")
    p.add_argument("--unlocated", action="store_true",
                   help="every geographical entry with no geo:, area: or frame:")
    p.add_argument("--terms", type=int, default=4,
                   help="how many of an entry's names to search (default 4)")
    p.add_argument("--api-limit", type=int, default=12,
                   help="up to this many entities, the per-name prefix search "
                        "runs as well as the one SPARQL query (default 12). "
                        "Above it only SPARQL does: the prefix search is a "
                        "round trip per name and takes a hard 429 on a sweep")
    p.add_argument("--pairs", dest="pairs_only", action="store_true",
                   help="print only the candidates corroborated by the entry's "
                        "own coordinate, as the `ID=Q… # why` lines "
                        "identify.py set --from reads. A worklist to review, "
                        "not an adoption; entries with no point of their own "
                        "are never listed, having no second witness")
    p.add_argument("--near", type=float, default=5.0, metavar="KM",
                   help="how close the entry's own point and the candidate's "
                        "must be for --pairs to list the row (default 5). Two "
                        "sources with no common ancestor agreeing to a few "
                        "kilometres is the corroboration; a hundred is a "
                        "different place with the same name")
    p.add_argument("--all-candidates", action="store_true",
                   help="show the ones outside the edition's window too. They "
                        "are hidden by default because a common English name "
                        "returns a dozen of them and the rejects are the noise")
    p.set_defaults(fn=run_propose)

    p = sub.add_parser("fill",
                       help="geo: from an authored link: wikidata:Q… or "
                            "link: geonames:…")
    p.add_argument("idents", nargs="*")
    p.add_argument("--all", action="store_true")
    p.add_argument("--replace", action="store_true",
                   help="overwrite an existing geo:. A point a human read off a "
                        "chart outranks one a query returned")
    p.add_argument("--commit", action="store_true")
    p.set_defaults(fn=run_fill)

    a = ap.parse_args()
    if a.build_window:
        return build_window(a.root)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
