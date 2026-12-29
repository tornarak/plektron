"""`harness apparatus` — what the book prints about itself, and the stores that hold it.

`toc`, `folio` and `authority` are each a *search over a store a human then reads*, and
**none resolves anything**: `authority` returns every match ranked by which field caught
it, because 52 sigla share 34 names. The printed list is explicitly open (folio 9's
asterism), so no hit is an answer too, and all three exit 0. `runs` and `informants` are
the gates on `edition/runs.json` and `edition/informants.json`.
"""
from __future__ import annotations

import sys

from ..authorities import load as load_authorities
from ..authorities import parse_citation as authority_parse
from ..authorities import record as authority_record
from ..authorities import search as authority_search
from ..authorities import sigla
from ..state import WINDOW, load_toc, toc_search, toc_window
from ._common import action, arg, group, opt, out


def register(cli):
    g = group(cli, "apparatus", "what the book prints about itself — look up an entry of "
              "its Contents or a work a citation might name, and check the stores of its "
              "printed lists, its chapters and its narrators")

    p = action(g, "toc", run_toc,
               help="ToC entries whose title matches a heading you've read "
               "off the page (word-set match) — for resolving a heading toc_window "
               "came back empty or thin on, against a folio you now know"
               "\n\nQUERY: heading text as read off the page.")
    arg(p, "query")
    opt(p, "--folio", type=int, default=None,
        help="sort matches near this folio first")

    p = action(g, "folio", run_folio,
               help="ToC entries near a *known* folio — use once the "
               "printed folio has been read off the page, not a substitute for "
               "toc_window's prediction"
               "\n\nFOLIO: the printed folio, as read.")
    arg(p, "folio", type=int)
    opt(p, "--span", type=int, default=WINDOW,
        help=f"folios either side of the target (default {WINDOW})")

    p = action(g, "authority", run_authority,
               help="works in edition/authorities.json matching a citation "
               "read in the body — the siglum (Dall, I), a bare name in prose "
               "(Krause reports…), a title, or any string off the printed entry. "
               "Every match is returned and ranked, never resolved to one"
               "\n\nQUERY: a citation or a name as read off the page, not a "
               "sentence: matching is word-set containment, so 'Krause' finds the "
               "prose reference and 'Krause reports' finds nothing. A footnote "
               "form ('Dall, I, p. 375.') is accepted whole — the volume and page "
               "locator are lifted out and the lift is echoed on stderr. Several "
               "queries are pooled into one table with a `query` column, which is "
               "the ordinary case — a page's footnotes name half a dozen works, "
               "and asking six times is six turns against a reader's budget. "
               "Omit to list all 74.")
    arg(p, "queries", nargs=-1, required=False, metavar="QUERY")
    opt(p, "--volume", default=None,
        help="volume the citation names (II or 2, either form); "
             "normally read out of the query itself. Excludes on "
             "contradiction, not absence — a work whose every siglum "
             "names a different volume drops out, one with no siglum "
             "or no recorded volume stays in")
    opt(p, "--sigla", is_flag=True,
        help="the resolution table instead: one row per cited_as entry "
             "rather than per work, so the collisions are visible at "
             "once; QUERY, if given, restricts to that name")
    opt(p, "--key", default=None,
        help="one work in full, printed blocks included — printed is "
             "the record and the parsed fields lose to it")
    opt(p, "--unlocated", is_flag=True,
        help="only works with neither doi nor url — the 36 with no "
             "copy located, i.e. the worklist")

    action(g, "runs", run_runs, pageable=False,
           help="the page-runs the reading view serves as one document "
           "instead of a leaf at a time — the printed Contents, List of "
           "Illustrations and Authorities Quoted, and each chapter, its span "
           "derived from the milestones — plus a census of what "
           "every leaf outside the transcription tracks was ruled, and "
           "everything wrong with the declarations. Reads and writes "
           "nothing; exit 1 on a declaration that cannot be true, which is a "
           "run over a leaf not ruled `apparatus`, a leaf ruled `apparatus` "
           "that no run names, a span its own store contradicts, a kind "
           "with no renderer, two pages claiming one folio at one rank, or "
           "an editor's leaf that is a different leaf. A folio two witnesses "
           "of *different* rank disagree on is reported, not fatal: rank "
           "resolves it, and the disagreement is usually a misread running "
           "title worth seeing")

    action(g, "informants", run_informants, pageable=False,
           help="the informant ledger `edition/informants.json` — who each "
           "item was taken down from, where and when — as a census by "
           "narrator, and its gate. Exit 1 when a record names an undeclared "
           "narrator, a field does not occur in the printed line it was "
           "parsed from, an item, page or entity does not exist, or a "
           "narrator has no record. A record outside its item's printed span, "
           "and an item with neither a record nor an `unattributed` "
           "declaration, are reported, not fatal. Reads and writes nothing; a "
           "text with no ledger reports an empty census and exits 0")


def run_toc(a) -> int:
    out(a, toc_search(load_toc(a.root), a.query, folio=a.folio))
    return 0


def run_folio(a) -> int:
    out(a, toc_window(load_toc(a.root), a.folio, [], span=a.span))
    return 0


def run_authority(a) -> int:
    works = load_authorities(a.root)
    queries = [q for q in (a.queries or ()) if q]
    if a.key:
        out(a, authority_record(works, a.key))
        return 0
    if a.sigla:
        if len(queries) > 1:
            raise ValueError(
                "--sigla with several queries: the table is one row per cited_as "
                "and a pooled one could not say which query reached which row. "
                "Ask for the whole table and read it, or query one name")
        out(a, sigla(works, queries[0] if queries else None))
        return 0
    if not queries:
        out(a, authority_search(works, "", volume=a.volume,
                                unlocated=a.unlocated))
        return 0
    # Pooled into one table, with `query` first where there is more than one.
    rows = []
    for raw in queries:
        # A footnote-form query carries a volume and a page locator that are not
        # searchable text. Lifting them out is echoed on stderr: a silently rewritten
        # query is an unexplainable miss.
        q, vol = authority_parse(raw)
        if a.volume is None and vol is not None:
            print(f"note: read volume {vol} out of {raw!r}; searching {q!r}",
                  file=sys.stderr)
        got = authority_search(works, q, volume=a.volume or vol,
                               unlocated=a.unlocated)
        if len(queries) == 1:
            out(a, got)
            return 0
        # A query that matched nothing gets a row saying so.
        rows.extend([{"query": raw, **r} for r in got]
                    or [{"query": raw, "matched": "(no match)"}])
    # Every row carries every key: one short row degrades TOON's tabular collapse for the
    # whole table.
    keys = list(dict.fromkeys(k for r in rows for k in r))
    out(a, [{k: r.get(k, "") for k in keys} for r in rows])
    return 0


def run_runs(a) -> int:
    from .. import apparatus

    rep = apparatus.check(a.root)
    out(a, rep["runs"], name="runs")
    # How many leaves of each kind exist says whether the runs cover what they should.
    # Measurement, never a gate.
    out(a, rep["leaf_kinds"], name="leaf_kinds", heading=True)
    if rep["leaves"]:
        out(a, rep["leaves"], name="leaves", heading=True)
    if rep["editor_leaves"]:
        out(a, rep["editor_leaves"], name="editor_leaves", heading=True)
    if rep["warnings"]:
        out(a, rep["warnings"], name="warnings", heading=True)
    if rep["errors"]:
        out(a, rep["errors"], name="errors", heading=True)
    # The folio count says how much of the book the locator, which every folio link a run
    # renders goes through, can reach.
    leaves = sum(r["leaves"] for r in rep["leaf_kinds"])
    print(f"{len(rep['runs'])} run(s), {leaves} leaf/leaves ruled, "
          f"{rep['folios']} folio(s) witnessed, "
          f"{len(rep['errors'])} error(s), {len(rep['warnings'])} warning(s)",
          file=sys.stderr)
    return 1 if rep["errors"] else 0


def run_informants(a) -> int:
    from .. import informants

    rep = informants.check(a.root)
    out(a, rep["census"], name="narrators")
    if rep["warnings"]:
        out(a, rep["warnings"], name="warnings", heading=True)
    if rep["errors"]:
        out(a, rep["errors"], name="errors", heading=True)
    print(f"{rep['records']} record(s), {rep['narrators']} narrator(s), "
          f"{len(rep['errors'])} error(s), {len(rep['warnings'])} warning(s)",
          file=sys.stderr)
    return 1 if rep["errors"] else 0
