"""`harness apparatus` — what the book prints about itself, and the stores that hold it.

`toc`, `folio` and `authority` are each a *search over a store a human then reads*, and
**none resolves anything**: `authority` returns every match ranked by which field caught
it, because 52 sigla share 34 names. The printed list is explicitly open (folio 9's
asterism), so no hit is an answer too, and all three exit 0. `runs` and `informants` are
the gates on `edition/runs.json` and `edition/informants.json`.

`queue`, `reconcile` and `check` are the pass that reads such a list off its leaves, by two
agents who see neither each other nor any answer (`harness/apparatus_read.py`).
"""
from __future__ import annotations

import sys

import click

from .. import apparatus_read as reading
from ..authorities import load as load_authorities
from ..authorities import parse_citation as authority_parse
from ..authorities import record as authority_record
from ..authorities import search as authority_search
from ..authorities import sigla
from ..state import WINDOW, load_toc, toc_search, toc_window
from ._common import action, arg, group, opt, out, page_refs, refs_arg, verdict

LIST = click.Choice(reading.LISTS)


def register(cli):
    g = group(cli, "apparatus", "what the book prints about itself — look up an entry of "
              "its Contents or a work a citation might name, and check the stores of its "
              "printed lists, its chapters and its narrators",
              sections=("Reading a list", "Looking something up", "The stores"))

    p = action(g, "queue", run_queue, section="Reading a list",
               help="deal one printed list to two readers: lays out a copy of the book for "
               "each, with the scans and nothing anyone has made of them, draws the leaves "
               "under a ruler, and prints the two prompts. Exit 1 where the list is read "
               "already or being read"
               "\n\nLIST: contents, illustrations, works or alphabet.")
    arg(p, "list", metavar="LIST", type=LIST)
    refs_arg(p, extra=", every leaf the list stands on")

    p = action(g, "reconcile", run_reconcile, section="Reading a list",
               help="how each of the two readers stands, and once both are done, their "
               "drafts brought into review/_apparatus/ and the copies removed. Exit 1 while "
               "one is out"
               "\n\nLIST: contents, illustrations, works or alphabet.")
    arg(p, "list", metavar="LIST", type=LIST)

    p = action(g, "check", run_check, section="Reading a list",
               help="the gate on both readings of a list, or of every list read: an entry "
               "that is not one, a leaf with none, pages out of order. Two entries of one "
               "title, and a list of illustrations at odds with the pictures found, are "
               "listed. Exit 1 on an error"
               "\n\nLIST: contents, illustrations, works or alphabet [every one read].")
    arg(p, "list", metavar="LIST", type=LIST, required=False)
    opt(p, "--known", is_flag=True,
        help="set each reading beside what edition/ holds of those leaves already: how "
             "well a reader does on a book whose answers are known. Measurement, never a gate")

    p = action(g, "accept", run_accept, section="Reading a list",
               help="put a list both readers have read into its store in edition/, marked as "
               "a model's, with the editor's answers laid over the first reading; and serve "
               "its leaves as one document where they are all apparatus. An open question "
               "holds nothing. Report by default. Exit 1 without two sound readings, or over "
               "a store that is the editor's"
               "\n\nLIST: contents, illustrations, works or alphabet.")
    arg(p, "list", metavar="LIST", type=LIST)
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    p = action(g, "doubts", run_doubts, section="Reading a list",
               help="what is still asked of the editor: where two readings part, and the "
               "readers' notes"
               "\n\nLIST: contents, illustrations, works or alphabet [every one read].")
    arg(p, "list", metavar="LIST", type=LIST, required=False)

    p = action(g, "answer", run_answer, section="Reading a list",
               help="the editor's word on one thing `doubts` asks. With no flag the first "
               "reading is right, or an entry only the second has belongs in the list. "
               "Report by default"
               "\n\nLIST: contents, illustrations, works or alphabet. "
               "ITEM: the number `doubts` gives; `notes`, the readers' notes are dealt with.")
    arg(p, "list", metavar="LIST", type=LIST)
    arg(p, "item", metavar="ITEM")
    opt(p, "--field", metavar="NAME", help="which field of the entry it is about")
    opt(p, "--value", metavar="TEXT", help="what the field says")
    opt(p, "--as", "as_", metavar="U+XXXX[+U+XXXX]",
        help="which character a letter of the alphabet is, by codepoint, a letter and its "
             "marks each by itself")
    opt(p, "--second", is_flag=True, help="the second reader has the field right")
    opt(p, "--gone", is_flag=True, help="there is no such entry")
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    action(g, "letters", run_letters, section="Reading a list", pageable=False,
           help="every letter the book's key explains, cut from the scan beside the character "
           "proposed for it, what that character is to the workspace now, and whether the "
           "editor has ruled it: a page, opened in the browser. `answer alphabet` rules one")

    p = action(g, "approve", run_approve, section="Reading a list",
               help="the editor's yes to a whole list: it is a model's no longer. Exit 1 "
               "while anything is asked"
               "\n\nLIST: contents, illustrations, works or alphabet.")
    arg(p, "list", metavar="LIST", type=LIST)
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    p = action(g, "toc", run_toc, section="Looking something up",
               help="ToC entries whose title matches a heading you've read "
               "off the page (word-set match) — for resolving a heading toc_window "
               "came back empty or thin on, against a folio you now know"
               "\n\nQUERY: heading text as read off the page.")
    arg(p, "query")
    opt(p, "--folio", type=int, default=None,
        help="sort matches near this folio first")

    p = action(g, "folio", run_folio, section="Looking something up",
               help="ToC entries near a *known* folio — use once the "
               "printed folio has been read off the page, not a substitute for "
               "toc_window's prediction"
               "\n\nFOLIO: the printed folio, as read.")
    arg(p, "folio", type=int)
    opt(p, "--span", type=int, default=WINDOW,
        help=f"folios either side of the target (default {WINDOW})")

    p = action(g, "authority", run_authority, section="Looking something up",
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

    action(g, "runs", run_runs, pageable=False, section="The stores",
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

    action(g, "informants", run_informants, pageable=False, section="The stores",
           help="the informant ledger `edition/informants.json` — who each "
           "item was taken down from, where and when — as a census by "
           "narrator, and its gate. Exit 1 when a record names an undeclared "
           "narrator, a field does not occur in the printed line it was "
           "parsed from, an item, page or entity does not exist, or a "
           "narrator has no record. A record outside its item's printed span, "
           "and an item with neither a record nor an `unattributed` "
           "declaration, are reported, not fatal. Reads and writes nothing; a "
           "text with no ledger reports an empty census and exits 0")


def run_queue(a) -> int:
    from ..dispatch import Unready
    refs = page_refs(a)
    try:
        reading.lay(a.list, refs, a.root)
    except Unready as e:
        raise click.ClickException(str(e)) from None
    click.echo("\n---\n".join(reading.prompts(a.list, refs, a.root)))
    click.echo("\nSend each prompt, unedited, to one apparatus-reader, the second about "
               f"ten seconds after the first; then "
               f"`harness apparatus reconcile {a.list}`.", err=True)
    return 0


def run_reconcile(a) -> int:
    rows = reading.take(a.list, a.root)
    out(a, rows)
    left = [r["reader"] for r in rows if r["state"] != "read"]
    return verdict(a, 1 if left else 0,
                   f"still out: {', '.join(left)}" if left else "both readings are in")


def run_check(a) -> int:
    names = [a.list] if a.list else [n for n in reading.LISTS if reading.load(n, a.root)]
    if a.known:
        out(a, [{"list": n, **row} for n in names if n != "alphabet"
                for row in reading.against_store(n, a.root)])
        return 0
    rows, bad = [], 0
    for n in names:
        for who in ("first", "second"):
            if reading.load(n, a.root, who == "second") is None:
                rows.append({"list": n, "reader": who, "kind": "missing", "what": "no reading"})
                continue
            said = reading.issues(n, a.root, who == "second")
            bad += len(said["errors"])
            rows += [{"list": n, "reader": who, "kind": k, "what": w}
                     for k in ("errors", "warnings") for w in said[k]]
    out(a, rows)
    if a.list and not any(reading.load(a.list, a.root, s) for s in (False, True)):
        return verdict(a, 1, f"{a.list} has not been read")
    return verdict(a, 1 if bad else 0, f"{bad} error(s)" if bad else
                   "sound" if names else "no list has been read")


def _or_refuse(act, a) -> int:
    try:
        out(a, act(a.list, a.root, a.commit))
    except ValueError as e:
        raise click.ClickException(str(e)) from None
    return 0


def run_accept(a) -> int:
    return _or_refuse(reading.accept, a)


def run_doubts(a) -> int:
    names = [a.list] if a.list else [n for n in reading.LISTS
                                     if reading.load(n, a.root, second=True)]
    out(a, [row for n in names for row in reading.asked(n, a.root)])
    return 0


def run_answer(a) -> int:
    if sum(map(bool, (a.value is not None, a.as_, a.second, a.gone))) > 1:
        raise click.UsageError("--value, --as, --second and --gone each answer it: give one")
    if a.as_:
        if a.list != "alphabet" or a.field:
            raise click.UsageError("--as says which character a letter of the alphabet is")
        a.field, a.value = "codepoints", a.as_
    out(a, reading.answer(a.list, a.item, a.root, field=a.field, value=a.value,
                          second=a.second, gone=a.gone, commit=a.commit))
    return 0


def run_letters(a) -> int:
    import webbrowser

    from .. import letters
    p = letters.sheet(a.root)
    left = letters.waiting(a.root)
    webbrowser.open(p.resolve().as_uri())
    click.echo(p)
    click.echo(f"{len(left)} to rule: {' '.join(left)}" if left else "every letter is ruled",
               err=True)
    return 0


def run_approve(a) -> int:
    return _or_refuse(reading.approve, a)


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
