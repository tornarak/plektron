"""`harness tei` — the edition's TEI, the rulings it joins, and the seam state.

The group's domain is `tei/`, which the generator writes and nothing else does
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass"): how a
page is built (`generate`), what gates it (`validate`, `header`), what names the
elements inside it (`ids`), and what crosses a page boundary (`state`, `ledger`).
What it joins, and what is still unanswered, is `harness ruling`'s.
"""
from __future__ import annotations

import sys
from pathlib import Path

from ..context import build_context
from ..emit import emit_lines
from ..entities import load as load_entities
from ..generate import Unready, generate
from ..ids import check_page as check_ids
from ..layout import stem_for
from ..parallel import ptrack
from ..render import mode, progress, report, rule
from ..state import build_ledger, entry_state, ledger_rows
from ..text import held
from ..validate import CORPUS_HEADER, check_corpus_header, validate
from ._common import (
    action,
    group,
    opt,
    out,
    out_per_ref,
    page_refs,
    refs_arg,
    say_unread,
)


def register(cli):
    g = group(cli, "tei", "the edition's TEI: built by rule from the stores "
              "and their rulings, the gates on it, structural ids, and the "
              "seam state",
              sections=("The edition", "Structure", "Seam state"),
              section="The passes")


    p = action(g, "generate", run_generate, section="The edition",
               help="build the edition's TEI page from gt/zones/, gt/ocr/ and the "
               "stores' rulings into tei/ — paragraph boundaries off the keyed zone "
               "labels, the folio off the running title, every ruling joined, and "
               "every judgement no store answers yet left as a comment naming "
               "itself. Written where the page built differs from the file on disk")
    refs_arg(p, all_="every page with a text, published unreviewed or keyed")

    p = action(g, "validate", run_validate, section="The edition",
               help="the gate on a page's TEI. Exit 1 on FAIL. Checks "
               "the output contract, that every @facs resolves against a supplied "
               "zone or OCR line, and that every Tier-1 span carries a @resp rank — "
               "an unmarked span being indistinguishable from a ratified one to "
               "anything that does not look")
    refs_arg(p, all_="every page in tei/",
             extra=", each rendered as its own report under a `# REF` line — "
                   "prose does not pool, so this is the one action that does not")
    opt(p, "--ratified", is_flag=True,
        help="expect human-ratified provenance (resp='#ed') on Tier-1 "
             "spans instead of a model's '#llm'; a "
             "remaining '#llm' becomes a worklist line")
    _schema_opt(p)

    p = action(g, "state", run_state, section="Seam state",
               help="one page's seam record — the folio predicted for it, "
               "what that prediction rests on, and which headings are believed "
               "open. expected_folio is null wherever the chain of transcribed "
               "pages breaks, which means read it off the image, not that anything "
               "failed")
    # No `--all`: `tei ledger` *is* the corpus form of this.
    refs_arg(p)

    p = action(g, "ids", run_ids, section="Structure",
               help="check one page's structural ids against the scheme "
               "{kind}-{PP-NNN}-{ordinal}, where the ordinal is the element's "
               "position among same-kind elements in document order — so every id "
               "is recomputable from the tree alone. Each move is listed with the "
               "neighbours' @prev/@next that name the old id. Writes nothing: the "
               "generator mints these ids, so a move is a generator defect")
    refs_arg(p, all_="every page in tei/")

    p = action(g, "ledger", run_ledger, section="Seam state",
               help="the seam table across every scan — folio, heading "
               "fold, and whether an element runs across the gap after each page. "
               "That last is read off the pages' @part/@next in tei/, which the "
               "generator writes; 'unknown' means this page or the next is not in "
               "tei/, not that it is closed")
    opt(p, "--part", type=int, default=None, help="restrict to one part")
    opt(p, "--untranscribed", is_flag=True,
        help="refs with no page in tei/ — bare, one per line, to "
             "pipe into xargs; a JSON array under --json")

    p = action(g, "header", run_header, section="The edition",
               help="the gate on the corpus teiHeader — that it exists, "
               "and that the provenance ranks it declares are exactly the ones "
               "`tei validate` enforces on every page. Two files hold one fact; "
               "without this they can drift apart silently, because a page is a "
               "fragment and never resolves @resp locally. Exit 1 on FAIL")
    _schema_opt(p)


    p = action(g, "book", run_book, section="The edition",
               help="join the text's pages into one TEI document, tei/book.xml: a "
               "paragraph the page turn cut is whole, the Contents nests the "
               "divisions, every note, page, picture and text has an id and each "
               "reference names the one it points at, and each entity named has its "
               "record. Lists what it left as the pages have it, which does not fail "
               "it. Refuses to write a file that is not conformant TEI, and exits 1")
    opt(p, "--out", metavar="FILE", help="where to write it [tei/book.xml]")


def _schema_opt(p) -> None:
    """`--schema/--no-schema`, on by default, on both TEI gates.

    The library functions default it *off* instead, for the test suite's many calls. It
    costs milliseconds, except that a page which fails compiles the whole grammar once
    (`schema.check`).
    """
    opt(p, "--schema/--no-schema", "schema", default=True,
        help="also check the file is conformant TEI, against the "
             "committed data/tei_all.rng. Catches what project rules cannot — an "
             "invented attribute, a value of the wrong datatype [on]")


def _render_gate(a, rep, name: str | None = None) -> int:
    """Print a Report, as rendered text or under `--json` as data, and return its exit
    code.

    `name` is the ref, given only when there are several: under `--json` it names the
    page's section, without which the output would not parse as one document."""
    if getattr(a, "json", False):
        out(a, {"ok": rep.ok, "errors": rep.errors, "warnings": rep.warnings,
                "worklist": rep.worklist, "metrics": rep.metrics}, name)
    else:
        if name:
            print(f"# {name}" if mode(a) == "toon" else rule(name))
        print(report(rep.render(), mode(a)))
    return 0 if rep.ok else 1


def _in_tei(root: Path) -> list[str]:
    """Every ref with a page in `tei/`; `corpus-header.xml` drops out, its stem being no
    ref. A store rather than a farm, so an empty `tei/` answers empty."""
    from ..paths import all_refs
    return all_refs(root, "tei")


def _generatable(root: Path) -> list[str]:
    """Every page holding both inputs, the text at either rank a page may be built
    at (`readings.text_refs`). A page with text and no zones has no paragraph
    boundaries to honour."""
    from ..readings import text_refs, zone_refs
    return sorted(set(text_refs(root)) & set(zone_refs(root)))


def run_generate(a) -> int:
    """Report per ref. A page it cannot build is `Unready` with the verb that fixes it:
    a row, with the rest still built, and exit 1.

    A full build also lists the rulings no page reached (`ruling check`, which gates)."""
    from ..text import held
    with held():
        code = _generate(a)
    say_unread(a.root)
    return code


def _generate(a) -> int:
    from ..generate import stores
    from ..readings import text_refs
    from ..rulings import Consulted, unreached

    # Text with no zones is in the list, unlike `_generatable`'s, so that it is refused by
    # name. Zones with no text are the ordinary state of a book half read, and stay out.
    named = page_refs(a)
    refs = named or text_refs(a.root)
    used = None if named else Consulted()
    # The stores that are the same on every page, read once for the run. A single ref
    # would pay the same read inside `build`.
    shared = stores(a.root) if len(refs) > 1 else None
    rows, unready = [], 0
    with progress("generating") as tick:
        for r in ptrack(refs, tick):
            try:
                rows.append(generate(r, a.root, shared=shared, consulted=used))
            except Unready as e:
                from ..generate import skipped
                rows.append(skipped(r, str(e)))
                unready += 1
    out(a, rows)
    if used is not None and unready:
        # What only an unbuilt page reaches would read as dead.
        print(f"rulings not checked: {unready} page(s) could not be built", file=sys.stderr)
    elif used is not None:
        dead_and_moved(a, unreached(a.root, refs, used, []))
    return 1 if unready else 0


def dead_and_moved(a, r: dict) -> None:
    """The rulings no page reached, and those whose text has changed since."""
    if r["dead"]:
        # A row names its anchor in `key`; the form in it, where it has one, comes last.
        from ..names import key_of
        forms = {"language": 1, "language_here": 2, "entity_link": 3}
        out(a, [{**d, "names": key_of(d["key"].split(" ", forms[d["kind"]] - 1)[-1], a.root)
                 if d["kind"] in forms else ""} for d in r["dead"]], "dead", heading=True)
    if r["moved"]:
        out(a, r["moved"], "moved", heading=True)


def run_validate(a) -> int:
    # The one action that does not pool: its payload is a rendered report. Exit is the
    # worst across refs.
    refs = page_refs(a) or _in_tei(a.root)
    # The entity store, even for a single ref: `build_context` and `validate` each read it
    # on every page.
    store = load_entities(a.root)
    # Validated under the bar, rendered after it: a `print` inside the loop would be
    # redrawn over.
    reps = []
    with progress("validating") as tick, held():
        for r in ptrack(refs, tick):
            ctx = build_context(r, a.root, store=store)
            page = a.root / "tei" / f"{stem_for(ctx['page_ref'], a.root)}.xml"
            reps.append((r if len(refs) > 1 else None,
                         validate(page, ctx, store=store, ratified=a.ratified,
                                  schema=a.schema)))
    worst = 0
    for name, rep in reps:
        worst = max(worst, _render_gate(a, rep, name))
    return worst


def run_header(a) -> int:
    return _render_gate(a, check_corpus_header(a.root, schema=a.schema))


def run_book(a) -> int:
    from .. import tei_book
    from ..atomic import write_atomic
    if not (a.root / CORPUS_HEADER).exists():
        print(f"no {CORPUS_HEADER}: a book's TEI opens with its header", file=sys.stderr)
        return 1
    with progress("joining") as tick:
        book = tei_book.build(a.root, tick)
        errors = tei_book.errors(book, a.root)
    path = Path(a.out) if a.out else a.root / tei_book.FILE
    if not errors:
        write_atomic(path, tei_book.serialize(book))
    out(a, {"file": "" if errors else str(path), **book.counts}, name="book")
    if book.problems:
        out(a, book.problems, name="left", heading=True)
    if errors:
        out(a, [{"error": e} for e in errors], name="errors", heading=True)
    return 1 if errors else 0


def run_state(a) -> int:
    with progress("reading seam state") as tick:
        rows = [(r, entry_state(r, a.root)) for r in ptrack(page_refs(a), tick)]
    out_per_ref(a, rows)
    return 0


def run_ids(a) -> int:
    refs = page_refs(a) or _in_tei(a.root)
    with progress("checking") as tick:
        rows = [(r, check_ids(r, a.root)) for r in ptrack(refs, tick)]
    out_per_ref(a, rows)
    return 0


def run_ledger(a) -> int:
    if a.untranscribed:
        # A work queue, not a document: bare refs pipe into xargs.
        from ..refs import parse_ref
        led = build_ledger(a.root)
        refs = [r for r, v in led.items()
                if not v["transcribed"]
                and (a.part is None or parse_ref(r)[0] == a.part)]
        if getattr(a, "json", False):
            out(a, refs)
        else:
            print(emit_lines(refs))
        return 0
    out(a, ledger_rows(a.root, part=a.part))
    return 0
