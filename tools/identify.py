#!/usr/bin/env python3
"""Propose Wikidata identities for entities of **any** class, and derive the
Wikipedia title from the ones a human has adopted.

`gazetteer.py` answers *where* a place is, for the four geographical classes; this
answers *which item is this* for the others. `propose` reports and writes nothing; a
human writes the `link: wikidata:Q…` they believe, or hands it to `set`. The `link:
wikipedia:…` beside it is *derived* from that QID's `enwiki` sitelink and never searched
for separately.

**One name match is not an identification, so every class carries a type gate**
(`CLASSES`): a bare label match for "Parry" returns a poet, a sound and a village.

**A gate is a filter and never a verdict.** One survivor is reported as one, two as two,
and neither is adopted. The classes with no honest gate (`being:`, `event:`) are searched
ungated and say so; `animal:` is not searched at all.

**A taxon is matched on its scientific name, `P225`**, not on a label. An obsolete
binomial finds its own item where Wikidata holds one (`Agaricus muscarius`), and nothing
where it does not, never a silent redirect to the accepted name.

It talks to a live outside source, so it is a `tools/` script and not a harness verb.

    tools/identify.py propose --class taxon        every taxon at once
    tools/identify.py propose --missing            every entry with no wikidata:
    tools/identify.py propose person:nordenskiold
    tools/identify.py set taxon:gulo-gulo=Q46952 person:boas=Q57285
    tools/identify.py set --from scratch/ids.tsv --commit
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote


def _title(url: str) -> str:
    """The article title out of a `schema:about` URL, which SPARQL percent-encodes.
    For the report only: `set` takes its title from the `enwiki` sitelink."""
    return unquote(url.rsplit("/", 1)[-1]).replace("_", " ")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness.entities import ENTDIR, load, parse  # noqa: E402
from harness.entity_file import EntryFile  # noqa: E402
from harness.names import stored  # noqa: E402
from tools.gazetteer import SESSION, SPARQL, entities  # noqa: E402
from tools.gazetteer import search as gz_search  # noqa: E402

#: What each class is allowed to match, and what the answer has to be.
#:
#: `gate` is spliced into the query as a triple pattern the candidate must satisfy; `on`
#: says which field the name is matched against. The geographical four are absent:
#: `gazetteer.py propose` answers them, with geometry as a second witness.
CLASSES: dict[str, dict] = {
    # A human. The weakest gate: it leaves everyone who ever shared the surname, so the
    # row's description and dates must be read.
    "person": {"on": "label", "gate": "?item wdt:P31 wd:Q5 ."},
    # An ethnic group **or a people**, which in Wikidata are two classes and not a
    # hierarchy. Q41710 alone silently drops the Evens, the Yakuts and the Cossacks.
    "people": {"on": "label",
               "gate": "?item wdt:P31/wdt:P279* ?kind . "
                       "VALUES ?kind { wd:Q41710 wd:Q2472587 }"},
    # Matched on the scientific name itself (the module docstring).
    "taxon": {"on": "P225", "gate": "?item wdt:P31 wd:Q16521 ."},
    # An organisation.
    "institution": {"on": "label",
                    "gate": "?item wdt:P31/wdt:P279* wd:Q43229 ."},
    # A written work, **matched on its title, which is not in the entity file.** A
    # `source:` entry's canonical and aliases are sigla (`Krause, I`), which name nothing
    # in the world (`Sauer` finds a video game, past the gate). The title comes from
    # `edition/authorities.json` by the entry's `authority:` key.
    "source": {"on": "label", "terms": "authority",
               "gate": "?item wdt:P31/wdt:P279* wd:Q47461344 ."},
    # No honest gate: a Chukchee ke'let has no class in Wikidata to be an instance of.
    # Searched ungated, reported as ungated.
    "being": {"on": "label", "gate": "", "ungated": True},
    "event": {"on": "label", "gate": "", "ungated": True},
}

#: Not searched at all, each with the reason the report prints: "nothing to ask" is not
#: "asked and found nothing".
UNSEARCHABLE = {
    "animal": "an individual animal's name — Wikidata has no such item",
    "place": "geographical — tools/gazetteer.py propose answers this class",
    "land": "geographical — tools/gazetteer.py propose answers this class",
    "water": "geographical — tools/gazetteer.py propose answers this class",
    "river": "geographical — tools/gazetteer.py propose answers this class",
}

_Q = """
SELECT ?item ?name ?desc ?article ?born ?died WHERE {
  VALUES ?name { %(values)s }
  %(match)s
  %(gate)s
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
  OPTIONAL { ?item wdt:P569 ?born }
  OPTIONAL { ?item wdt:P570 ?died }
  OPTIONAL {
    ?article schema:about ?item ;
             schema:isPartOf <https://en.wikipedia.org/> .
  }
}
"""

_MATCH = {
    "label": "?item rdfs:label|skos:altLabel ?name .",
    # A plain literal: matching `P225` with an `@en` tag returns nothing at all.
    "P225": "?item wdt:P225 ?name .",
}


def _cyrillic(s: str) -> bool:
    return any("Ѐ" <= c <= "ӿ" for c in s)


#: Ligatures the print uses and Wikidata does not. For the query only: `Rubus chamæmorus`
#: is what page 1-101 sets, and the store reproduces the print.
_LIG = {"æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe", "ﬁ": "fi"}


def _variants(name: str, on: str) -> list[str]:
    """Every spelling worth asking for one stored name, the store's own first.

    Three folds: the ligatures above; NFC, which a query literal must be to match; and,
    for a scientific name only, the lower-cased species epithet, which the print
    capitalises (`Cetraria Islandica`).
    """
    out = [name]
    folded = "".join(_LIG.get(c, c) for c in name)
    out.append(folded)
    out.append(unicodedata.normalize("NFC", folded))
    if on == "P225":
        parts = folded.split()
        if len(parts) > 1:
            out.append(" ".join([parts[0]] + [p.lower() for p in parts[1:]]))
    seen, uniq = set(), []
    for v in out:
        v = unicodedata.normalize("NFC", v).strip()
        if v and v not in seen:
            seen.add(v)
            uniq.append(v)
    return uniq


def _ask(names: list[str], cls: str) -> dict[str, list[dict]]:
    """`{name asked: [candidate, …]}` for one class, in one query.

    Never a round trip per name, which takes a hard 429 (`gazetteer.sparql_names`).
    """
    if not names:
        return {}
    spec = CLASSES[cls]
    if spec["on"] == "P225":
        values = " ".join(f'"{n}"' for n in sorted(set(names)))
    else:
        values = " ".join(
            f'"{n}"@{"ru" if _cyrillic(n) else "en"}'
            for n in sorted(set(names)))
    q = _Q % {"values": values, "match": _MATCH[spec["on"]],
              "gate": spec["gate"]}
    # POSTed: a `VALUES` block over a whole class is long enough for a `414 URI Too Long`.
    r = SESSION.post(SPARQL, data={"query": q},
                     headers={"Accept": "application/sparql-results+json"},
                     timeout=180)
    r.raise_for_status()
    out: dict[str, list[dict]] = {}
    for b in r.json()["results"]["bindings"]:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        name = b["name"]["value"]
        row = {
            "qid": qid,
            "desc": b.get("desc", {}).get("value", ""),
            "enwiki": _title(b.get("article", {}).get("value", "")),
            "born": b.get("born", {}).get("value", "")[:4],
            "died": b.get("died", {}).get("value", "")[:4],
        }
        bucket = out.setdefault(name, [])
        if not any(x["qid"] == qid for x in bucket):
            bucket.append(row)
    return out


_BY_QID = """
SELECT ?item ?desc ?article ?born ?died WHERE {
  VALUES ?item { %(values)s }
  %(gate)s
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
  OPTIONAL { ?item wdt:P569 ?born }
  OPTIONAL { ?item wdt:P570 ?died }
  OPTIONAL {
    ?article schema:about ?item ;
             schema:isPartOf <https://en.wikipedia.org/> .
  }
}
"""


def _gate_qids(qids: list[str], cls: str) -> dict[str, dict]:
    """The subset of `qids` the class's gate admits, with their descriptions.

    The fallback's second half: `wbsearchentities` is a prefix search with no notion of
    type, so its results must pass the same gate the sweep used. The fallback may be
    looser about *spelling*, never about *what the answer is*.
    """
    if not qids:
        return {}
    spec = CLASSES[cls]
    if spec.get("ungated"):
        return {q: {} for q in qids}
    q = _BY_QID % {"values": " ".join(f"wd:{x}" for x in sorted(set(qids))),
                   "gate": spec["gate"]}
    # POSTed, as in `_ask`.
    r = SESSION.post(SPARQL, data={"query": q},
                     headers={"Accept": "application/sparql-results+json"},
                     timeout=180)
    r.raise_for_status()
    out: dict[str, dict] = {}
    for b in r.json()["results"]["bindings"]:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        out[qid] = {
            "qid": qid,
            "desc": b.get("desc", {}).get("value", ""),
            "enwiki": _title(b.get("article", {}).get("value", "")),
            "born": b.get("born", {}).get("value", "")[:4],
            "died": b.get("died", {}).get("value", "")[:4],
        }
    return out


#: The names to ask for at one stage: 0 is the canonical alone, 1 the aliases, asked only
#: for an entry stage 0 left blank. **Never as peers**: an alias is *what the page prints*,
#: often a bare surname, and it would drown an exact answer (`Boas` beside `Franz Boas`).
#: An alias's rows are marked `[alias]`, since a surname match corroborates less.
def _terms(rec: dict, limit: int, authorities: dict | None = None,
           stage: int = 0) -> list[str]:
    spec = CLASSES.get(rec["class"], {})
    if spec.get("terms") == "authority":
        if stage:
            return []
        got = (authorities or {}).get(rec["authority"] or "")
        if not got:
            return []
        return [t for t in (got.get("title"), got.get("title_en")) if t][:limit]
    if stage == 0:
        return [rec["canonical"]] if rec["canonical"] else []
    names = []
    for a in rec["aliases"]:
        f = a["form"]
        if f and f != rec["canonical"] and f not in names:
            names.append(f)
    return names[:limit]


def _authorities(root: Path) -> dict:
    """`{key: record}` out of `edition/authorities.json`, for the titles of `source:`
    entries (`CLASSES`)."""
    import json
    p = root / "edition" / "authorities.json"
    if not p.exists():
        return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    return {a["key"]: a for a in doc.get("authorities", [])}


def _has(rec: dict, prefix: str) -> str:
    for v in rec["links"]:
        if v.startswith(prefix + ":"):
            return v.partition(":")[2]
    return ""


def _select(a, store: dict) -> list[str]:
    if a.idents:
        return list(a.idents)
    picked = [i for i, r in store.items()
              if r["class"] in CLASSES
              and (not a.cls or r["class"] == a.cls)
              and (not a.missing or not _has(r, "wikidata"))]
    return sorted(picked)


def run_propose(a) -> int:
    root = Path(a.root)
    store = load(root)
    auth = _authorities(root)
    idents = _select(a, store)

    unknown = [i for i in idents if i not in store]
    for i in unknown:
        print(f"{i}: no such entity", file=sys.stderr)
    idents = [i for i in idents if i in store]

    skipped: dict[str, list[str]] = {}
    todo: list[str] = []
    for i in idents:
        cls = store[i]["class"]
        if cls in UNSEARCHABLE:
            skipped.setdefault(UNSEARCHABLE[cls], []).append(i)
        elif cls not in CLASSES:
            skipped.setdefault(f"no query is defined for {cls}:", []).append(i)
        else:
            todo.append(i)

    # Grouped by class: the gate and the matched field are both class-scoped.
    by_class: dict[str, list[str]] = {}
    for i in todo:
        by_class.setdefault(store[i]["class"], []).append(i)

    if not a.pairs_only:
        print(f"# {len(todo)} entit(ies) in {len(by_class)} class(es)")
    uniq_n = multi_n = none_n = 0
    for cls, members in sorted(by_class.items()):
        spec = CLASSES[cls]
        # Two stages, canonical then aliases (`_terms`).
        asked: dict[int, dict[str, list[str]]] = {0: {}, 1: {}}
        hits: dict[int, dict[str, list[dict]]] = {0: {}, 1: {}}
        for stage in (0, 1):
            for i in members:
                if stage and any(hits[0].get(v) for v in asked[0].get(i, [])):
                    continue
                for n in _terms(store[i], a.terms, auth, stage):
                    for v in _variants(n, spec["on"]):
                        asked[stage].setdefault(i, []).append(v)
            try:
                hits[stage] = _ask(
                    sorted({v for vs in asked[stage].values() for v in vs}), cls)
            except Exception as e:                          # noqa: BLE001
                # Printed as a failure: an outage must never render as an absence.
                print(f"! {cls} stage {stage}: QUERY FAILED — {e}",
                      file=sys.stderr)
        gate = "ungated" if spec.get("ungated") else spec["gate"].strip()
        if not a.pairs_only:
            print(f"\n## {cls} — matched on {spec['on']}, {gate}")
        # The prefix search runs only where the sweep found nothing, and only when asked
        # for: it is a round trip per name. It finds what Wikidata spells differently
        # (`Even` for `Evens`).
        fallback: dict[str, dict[str, dict]] = {}
        if a.search:
            blank = [i for i in members
                     if not any(hits[s].get(v)
                                for s in (0, 1) for v in asked[s].get(i, []))]
            for i in blank[:a.search]:
                qids: list[str] = []
                for n in _terms(store[i], a.terms, auth, 0):
                    qids += gz_search(n, "ru" if _cyrillic(n) else "en")
                try:
                    fallback[i] = _gate_qids(qids, cls)
                except Exception as e:                      # noqa: BLE001
                    print(f"! {i}: FALLBACK FAILED — {e}", file=sys.stderr)

        for i in members:
            rec = store[i]
            found: dict[str, dict] = {}
            for stage in (0, 1):
                for v in asked[stage].get(i, []):
                    for row in hits[stage].get(v, []):
                        found.setdefault(
                            row["qid"],
                            {**row, "via": "alias"} if stage else row)
            for qid, row in fallback.get(i, {}).items():
                found.setdefault(qid, {**{"qid": qid, "desc": "", "enwiki": "",
                                          "born": "", "died": ""}, **row,
                                       "via": "search"})
            have = _has(rec, "wikidata")
            mark = ("=" if have else
                    "1" if len(found) == 1 else
                    "?" if found else "0")
            if not found:
                none_n += 1
            elif len(found) == 1:
                uniq_n += 1
            else:
                multi_n += 1
            # The single-candidate rows, spelled as `set` takes them: a worklist for a
            # human to edit and adopt, never an adoption.
            if a.pairs_only:
                if len(found) == 1 and not have:
                    row = next(iter(found.values()))
                    print(f"{i}={row['qid']}  # {rec['canonical']} — "
                          f"{row['desc'][:50]}")
                continue
            note = f"  (entry already says {have})" if have else ""
            print(f"{mark} {i:34} {rec['canonical']}{note}")
            for qid, row in sorted(found.items()):
                life = (f" ({row['born']}–{row['died']})"
                        if row["born"] or row["died"] else "")
                # An alias's or a prefix search's row says so: its name corroborates less
                # than an exact hit on the canonical.
                via = f" [{row['via']}]" if row.get("via") else ""
                print(f"      {qid:12} {row['desc'][:58]:58}{life}{via}")
                if row["enwiki"]:
                    print(f"      {'':12} en: {row['enwiki']}")

    if a.pairs_only:
        return 0

    for why, who in sorted(skipped.items()):
        print(f"\n# {len(who)} not searched — {why}")
        print("  " + ", ".join(who))

    print("\n1 one candidate   ? several   0 none   = the entry already links")
    print(f"{uniq_n} single, {multi_n} ambiguous, {none_n} unmatched")
    print("report only — nothing was written. Adopt with "
          "`identify.py set ID=Q… --commit`.")
    return 0


_PAIR = re.compile(r"^([a-z]+:[a-z0-9][a-z0-9-]*)\s*[=\t ]\s*(Q\d+)$")


def _pairs(a) -> list[tuple[str, str]]:
    """`ID=Q…` from the command line and from `--from`, in the order given.

    The file takes the same syntax, plus `#` comments and blank lines.
    """
    raw = list(a.pairs)
    if a.from_file:
        for ln in Path(a.from_file).read_text(encoding="utf-8").splitlines():
            ln = ln.split("#", 1)[0].strip()
            if ln:
                raw.append(ln)
    out = []
    for r in raw:
        m = _PAIR.match(r.strip())
        if not m:
            raise SystemExit(f"not an ID=Q… pair: {r!r}")
        out.append((m.group(1), m.group(2)))
    return out


def _with_links(text: str, links: list[str]) -> str:
    """An entry's file with these for its `link:` lines."""
    e = EntryFile.read(text)
    e.set("link", *sorted(links))
    return e.text()


def run_set(a) -> int:
    """`link: wikidata:Q…` written, and `link: wikipedia:…` derived from it.

    **The QID is the authored fact and the article title is not**: searching for the title
    separately would be a second identification able to disagree with the first. An entry
    that already names another QID is left alone without `--replace`.
    """
    root = Path(a.root)
    store = load(root)
    pairs = _pairs(a)
    if not pairs:
        raise SystemExit("nothing to set")

    missing = [i for i, _q in pairs if i not in store]
    for i in missing:
        print(f"{i}: no such entity", file=sys.stderr)
    pairs = [(i, q) for i, q in pairs if i in store]

    rows = entities(sorted({q for _i, q in pairs}))
    wrote = held = 0
    for ident, qid in pairs:
        rec = store[ident]
        got = rows.get(qid)
        if got is None:
            print(f"! {ident:34} {qid:10} NO SUCH ITEM")
            continue
        if got.get("failed"):
            print(f"! {ident:34} {qid:10} LOOKUP FAILED — {got['failed'][:50]}")
            continue
        have = _has(rec, "wikidata")
        if have and have != qid and not a.replace:
            print(f"= {ident:34} {qid:10} the entry says {have} "
                  f"— --replace overrides")
            held += 1
            continue
        links = [v for v in rec["links"]
                 if not v.startswith(("wikidata:", "wikipedia:"))]
        links.append(f"wikidata:{qid}")
        if got["enwiki"]:
            links.append(f"wikipedia:{got['enwiki'].replace(' ', '_')}")
        act = "~" if have else "+"
        print(f"{act} {ident:34} {qid:10} {got['label'][:28]:28} "
              f"{'en:' + got['enwiki'] if got['enwiki'] else 'no en article'}")
        if a.commit:
            p = root / rec["path"] if not Path(rec["path"]).is_absolute() \
                else Path(rec["path"])
            text = _with_links(p.read_text(encoding="utf-8"), links)
            text = stored(text, root, ENTDIR)
            parse(text, where=str(p), root=root)
            p.write_text(text, encoding="utf-8")
            wrote += 1

    print("\n+ would be written   ~ would replace an existing identity   "
          "= left alone")
    print(f"{wrote} written" if a.commit else "report only; --commit writes")
    return 0


WP_API = "https://en.wikipedia.org/w/api.php"


def _qids_for_titles(titles: list[str]) -> dict[str, str]:
    """`{article title: QID}`, fifty titles a call, keyed by the title asked for.

    `pageprops`/`wikibase_item` is the sitelink read backwards. The API normalizes titles
    and follows redirects, so both maps are walked back to the title asked.
    """
    out: dict[str, str] = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        r = SESSION.get(WP_API, params={
            "action": "query", "prop": "pageprops", "ppprop": "wikibase_item",
            "redirects": 1, "titles": "|".join(chunk), "format": "json"},
            timeout=60)
        r.raise_for_status()
        q = r.json().get("query", {})
        alias = {n["from"]: n["to"] for n in q.get("normalized", [])}
        alias.update({n["from"]: n["to"] for n in q.get("redirects", [])})
        by_title = {p["title"]: (p.get("pageprops") or {}).get("wikibase_item")
                    for p in (q.get("pages") or {}).values()}
        for t in chunk:
            seen, cur = set(), t
            while cur in alias and cur not in seen:
                seen.add(cur)
                cur = alias[cur]
            if by_title.get(cur):
                out[t] = by_title[cur]
    return out


def run_fill(a) -> int:
    """`link: wikidata:Q…` derived from an authored `link: wikipedia:…`.

    The mirror of `set`: a title a human chose (`taˊɪrg̣ɪn` at *Addison's disease*) is
    already the identification, and its QID is read off the sitelink, so this needs no
    gate. It never touches an entry with a `wikidata:` of its own; where the two
    disagree, that is a finding for a human.
    """
    root = Path(a.root)
    store = load(root)
    todo = [(i, r) for i, r in sorted(store.items())
            if _has(r, "wikipedia") and not _has(r, "wikidata")
            and (i in a.idents if a.idents else True)]
    if not todo:
        print("nothing to fill — no entry carries a wikipedia: without a "
              "wikidata:")
        return 0

    got = _qids_for_titles(sorted({_has(r, "wikipedia").replace("_", " ")
                                   for _i, r in todo}))
    wrote = 0
    for ident, rec in todo:
        title = _has(rec, "wikipedia").replace("_", " ")
        qid = got.get(title)
        if not qid:
            print(f"  {ident:34} {title[:34]:34} NO ITEM BEHIND THAT ARTICLE")
            continue
        print(f"+ {ident:34} {title[:34]:34} {qid}")
        if a.commit:
            p = root / rec["path"] if not Path(rec["path"]).is_absolute() \
                else Path(rec["path"])
            text = _with_links(p.read_text(encoding="utf-8"),
                               [*rec["links"], f"wikidata:{qid}"])
            text = stored(text, root, ENTDIR)
            parse(text, where=str(p), root=root)
            p.write_text(text, encoding="utf-8")
            wrote += 1
    print(f"\n{wrote} written" if a.commit else "\nreport only; --commit writes")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="repo root (default .)")
    sub = ap.add_subparsers(dest="action", required=True)

    p = sub.add_parser("propose", help="candidate identities, type-gated by "
                                       "class")
    p.add_argument("idents", nargs="*")
    p.add_argument("--class", dest="cls", default="",
                   help="only this entity class")
    p.add_argument("--missing", action="store_true",
                   help="only entries carrying no link: wikidata: yet")
    p.add_argument("--terms", type=int, default=4,
                   help="how many of an entry's names to ask for (default 4)")
    p.add_argument("--search", type=int, default=0, metavar="N",
                   help="for up to N entries the exact sweep missed, also run "
                        "the per-name prefix search and gate its results by "
                        "class. A round trip per name, so it is a number and "
                        "not a switch: a whole class through it takes a 429")
    p.add_argument("--pairs", dest="pairs_only", action="store_true",
                   help="print only the single-candidate rows, as the `ID=Q… "
                        "# name — description` lines `set --from` reads. A "
                        "worklist to edit and adopt, not an adoption")
    p.set_defaults(fn=run_propose)

    p = sub.add_parser("set", help="adopt an identity: link: wikidata:Q…, and "
                                   "link: wikipedia:… derived from it")
    p.add_argument("pairs", nargs="*", metavar="ID=Q…")
    p.add_argument("--from", dest="from_file", default="",
                   help="a file of ID=Q… lines; # comments allowed")
    p.add_argument("--replace", action="store_true",
                   help="overwrite an identity the entry already carries")
    p.add_argument("--commit", action="store_true")
    p.set_defaults(fn=run_set)

    p = sub.add_parser("fill", help="wikidata: derived from an authored "
                                    "wikipedia: article title")
    p.add_argument("idents", nargs="*")
    p.add_argument("--commit", action="store_true")
    p.set_defaults(fn=run_fill)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
