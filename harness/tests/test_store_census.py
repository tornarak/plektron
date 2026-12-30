"""Every prose figure that counts a store, against the store's own reader.

Each claim names one document, the regex that anchors the figure in its sentence, and
the reader that answers it. A table and not a sweep, because a regex cannot tell a live
count from a historical one.

A figure belongs here only if the set it counts is closed: the book's bibliography and
sigla, the rasters, the pages with figures. For a set that grows, like the entities,
delete the figure from the prose. And a figure stands in one document, the one that owns
the store.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"
WORKSPACE = PROJECT.parent


# --------------------------------------------------------------- the readers
#
# Each answers through the store's own parser where it has one, never a scrape: a regex
# over the markdown counts rows the parser rejects.

def _glob(rel: str) -> int:
    return len(list((PROJECT / rel).glob("chukchi-*.xml")))


def _authorities(kind: str) -> int:
    from harness import apparatus
    if kind == "printed":
        doc = json.loads((PROJECT / "edition" / "authorities.json").read_text("utf-8"))
        return doc["source"]["count"]
    if kind == "records":
        return len(apparatus._authorities(PROJECT))
    sigla = apparatus.sigla(PROJECT)
    if kind == "sigla_rows":
        return len(sigla)
    if kind == "sigla_names":
        return len({r["name"] for r in sigla})
    raise AssertionError(kind)


COUNTS = {
    "fig_pages":      lambda: _glob("gt/fig"),
    "zone_pages":     lambda: _glob("gt/zones"),
    "scans":          lambda: len(list((PROJECT / "scans").glob("chukchi-*.png"))),
    "entities":       lambda: len(list((WORKSPACE / "edition" / "entities").glob("*/*.md"))),
    "works_printed":  lambda: _authorities("printed"),
    "works_records":  lambda: _authorities("records"),
    "sigla_rows":     lambda: _authorities("sigla_rows"),
    "sigla_names":    lambda: _authorities("sigla_names"),
}


# ----------------------------------------------------------------- the claims

@dataclass(frozen=True)
class Claim:
    doc: str
    key: str
    pattern: str
    #: Derived and gitignored, so absent on a fresh clone rather than wrong.
    derived: bool = False


CLAIMS = (
    Claim("CLAUDE.md", "scans",
          r"scans/\s+the (\d+) rasters, 300 dpi", derived=True),
    Claim("docs/apparatus.md", "fig_pages",
          r"The (\d+) pages with figures have been segmented"),
    # Easily confused: `source.count` is the folios 3-9 list, and the record count
    # includes the unprinted `jochelson1905`.
    Claim("docs/apparatus.md", "works_printed",
          r"front\.authorities-quoted`\): \*\*(\d+) works\*\*"),
    Claim("docs/apparatus.md", "works_records",
          r"not the record count\.\*\* The store holds \*\*(\d+)\*\*"),
    Claim("docs/apparatus.md", "sigla_names",
          r"one entry per volume — (\d+) printed\n?\s*sigla"),
    Claim("docs/apparatus.md", "sigla_rows",
          r"sigla, (\d+) `cited_as` entries"),
)


def _text(doc: str) -> str:
    return (REPO / doc).read_text(encoding="utf-8")


@pytest.mark.parametrize("c", CLAIMS, ids=lambda c: f"{c.doc}:{c.key}")
def test_the_claim_is_still_where_the_gate_looks(c: Claim):
    """If this fails the prose was reworded: re-anchor the pattern, do not delete the
    entry."""
    assert re.search(c.pattern, _text(c.doc)), (
        f"{c.doc}: nothing matches {c.pattern!r} any more. The sentence stating "
        f"{c.key!r} was reworded or removed, so this gate has stopped checking "
        "it. Re-anchor the pattern against the new wording.")


@pytest.mark.parametrize("c", CLAIMS, ids=lambda c: f"{c.doc}:{c.key}")
def test_the_figure_matches_the_store(c: Claim):
    if c.derived and not (PROJECT / "scans").exists():
        pytest.skip("scans/ is derived and absent from this clone")
    m = re.search(c.pattern, _text(c.doc))
    assert m, "covered by the companion test; skipping the arithmetic"
    assert int(m.group(1)) == COUNTS[c.key](), (
        f"{c.doc} says {m.group(1)} for {c.key!r}; the store's own reader says "
        f"{COUNTS[c.key]()}. The doc is stale — or the store changed and the "
        "prose is the record of what it used to be.")


def test_every_reader_answers():
    """`scans` is exempt: derived, and absent from a clone."""
    for key, fn in COUNTS.items():
        if key == "scans" and not (PROJECT / "scans").exists():
            continue
        assert fn() > 0, f"{key} reader returned nothing — the gate is hollow"


def test_the_two_authorities_quantities_are_not_the_same_number():
    """The difference is `source.unprinted`: `jochelson1905`, cited in parts 2 and 3 and
    too late for part 1's list."""
    doc = json.loads((PROJECT / "edition" / "authorities.json").read_text("utf-8"))
    assert COUNTS["works_records"]() == \
        COUNTS["works_printed"]() + len(doc["source"]["unprinted"])
    assert COUNTS["works_records"]() != COUNTS["works_printed"]()


def test_sigla_rows_exceed_the_names_they_resolve():
    """A siglum printed across several volumes is a row per volume."""
    assert COUNTS["sigla_rows"]() > COUNTS["sigla_names"]()
