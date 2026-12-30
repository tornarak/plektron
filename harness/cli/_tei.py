"""`harness tei` — the edition's TEI: the pages, and what gates them.

The group's domain is `tei/`, which the generator writes and nothing else does
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass"): how a
page is built (`generate`), what gates it (`validate`, `header`), and the pages made one
document (`book`). What it joins, and what is still unanswered, is `harness ruling`'s.
"""
from __future__ import annotations

import sys
from pathlib import Path

from ..pages import Pages, remember
from ..refs import norm_ref
from ..render import mode, progress, report, rule
from ..text import held
from ..validate import CORPUS_HEADER, FIXES, REBUILD, check_corpus_header
from ._common import (
    action,
    group,
    opt,
    out,
    page_refs,
    refs_arg,
    say_unread,
)


def register(cli):
    g = group(cli, "tei", "the edition's pages: built by rule from the stores "
              "and their rulings, and the gates on them",
              sections=("The edition",))


    p = action(g, "generate", run_generate, section="The edition",
               help="build the edition's TEI page from gt/zones/, gt/ocr/ and the "
               "stores' rulings into tei/ — paragraph boundaries off the keyed zone "
               "labels, the folio off the running title, every ruling joined, and "
               "every judgement no store answers yet left as a comment naming "
               "itself. Written where the page built differs from the file on disk. "
               "Lists the lines that changed, then checks what it built as `tei "
               "validate` does. Exit 1 where a page cannot be built or fails")
    refs_arg(p, all_="every page with a text, published unreviewed or keyed")
    opt(p, "--full", is_flag=True,
        help="every changed line, however many: past 60 a page is a count of them")

    p = action(g, "validate", run_validate, section="The edition",
               help="the gate on a page's TEI. Exit 1 on FAIL. Checks "
               "the output contract, that every @facs resolves against a supplied "
               "zone or OCR line, and that every Tier-1 span carries a @resp rank — "
               "an unmarked span being indistinguishable from a ratified one to "
               "anything that does not look")
    refs_arg(p, all_="every page in tei/",
             extra=", each rendered as its own report under a `# REF` line — "
                   "prose does not pool, so this is the one action that does not")
    _schema_opt(p)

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

    p = action(g, "figrefs", run_figrefs, section="The edition",
               help="every cross-reference the pages print at a picture — "
               "`(Plate XXVII, Fig. 3)`, `Fig. 87 represents a knife` — and what "
               "became of each: the crop it points at, or which of the three "
               "things stopped it. **The states are not equally interesting.** "
               "`a store declined` is the figure track's worklist — a plate "
               "`gt/fig/` has not boxed yet — and clears as the keying "
               "proceeds. The other two are the guards working: `another "
               "author's` is a plate of Nelson's or Schrenck's that "
               "`Authorities Quoted` named, and `outside the book's numbers` is "
               "a number the printed List of Illustrations does not carry, this "
               "book stopping at Plate XXXV and Fig. 302. "
               "**A refusal is the safe outcome and a link is the one to "
               "doubt**: a reference pointed at the wrong picture reads as "
               "correct, which is why this exists — seven of them were servable "
               "until a sweep counted them. Goes through the same join the "
               "reading view serves, so it cannot report one thing and show "
               "another. Reads and writes nothing; reports, never gates")
    refs_arg(p, all_="every page the reading view can show")
    opt(p, "--refused", is_flag=True,
        help="only the marks that do not link. The counts are over everything "
             "either way, so a filtered listing still says what it is a part of")
    opt(p, "--limit", type=int, default=0, metavar="N",
        help="stop the listing after N rows; the counts are unaffected [all]")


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


#: More changed lines than this and a page is a count of them, unless `--full`.
SHOWN = 60


def run_generate(a) -> int:
    """Build, say what changed, check what was built. A page it cannot build is a row with
    the command that fixes it, the rest still built, and exit 1; so is one that fails its
    check.

    A full build also lists the rulings no page reached (`ruling check`, which gates)."""
    with held():
        code = _generate(a)
    say_unread(a.root)
    return code


def _generate(a) -> int:
    from ..readings import text_refs
    from ..rulings import Consulted, unreached

    # Text with no zones is in the list, unlike `_generatable`'s, so that it is refused by
    # name. Zones with no text are the ordinary state of a book half read, and stay out.
    named = page_refs(a)
    refs = [norm_ref(r) for r in named or text_refs(a.root)]
    used = None if named else Consulted()
    with Pages(a.root, len(refs)) as run:
        with progress("building") as tick:
            built = run.build(refs, used, tick)
        good = [b.ref for b in built if not b.why]
        with progress("checking") as tick:
            reps = run.check(good, schema=True, tick=tick)
    changed = [b for b in built if b.changed]
    if changed:
        few = a.full or sum(len(b.changed) for b in changed) <= SHOWN
        out(a, [{"ref": b.ref, "line": n, "was": was, "now": now}
                for b in changed for n, was, now in b.changed] if few else
            [{"ref": b.ref, "lines": len(b.changed)} for b in changed],
            "changed", heading=True)
    unready = [{"ref": b.ref, "why": b.why} for b in built if b.why]
    if unready:
        out(a, unready, "not built", heading=True)
    found = [{"ref": ref, "kind": f.kind, "finding": f.text, "step": f.step,
              # Just built from the stores as they are: building again changes nothing.
              "fix": "a fault in the builder, not in the book: report it"
                     if (f.step, f.rule in FIXES) == (REBUILD[0], False) else f.fix}
             for ref, rep in zip(good, reps, strict=True) for f in rep.found()]
    if found:
        out(a, found, "found", heading=True)
    failed = sum(not rep.ok for rep in reps)
    new = sum(b.new for b in built)
    out(a, {"pages": len(built), "new": new, "changed": len(changed),
            "unchanged": len(good) - new - len(changed), "not_built": len(unready),
            "failed": failed}, "built", heading=True)
    if used is not None and unready:
        # What only an unbuilt page reaches would read as dead.
        print(f"rulings not checked: {len(unready)} page(s) could not be built",
              file=sys.stderr)
    elif used is not None:
        dead_and_moved(a, unreached(a.root, refs, used, []))
    if used is not None:
        remember(a.root)
    return 1 if unready or failed else 0


def dead_and_moved(a, r: dict) -> None:
    """The rulings no page reached, and those whose text, or the entries a link's word could
    mean, have changed since."""
    from ..names import key_of
    # A row names its anchor in `key`; the form in it, where it has one, comes last.
    forms = {"language": 1, "language_here": 2, "entity_link": 3}
    for name in ("dead", "moved"):
        if r[name]:
            out(a, [{**d, "names": key_of(d["key"].split(" ", forms[d["kind"]] - 1)[-1], a.root)
                     if d["kind"] in forms else ""} for d in r[name]], name, heading=True)


def run_validate(a) -> int:
    # The one action that does not pool its rows: its payload is a rendered report. Exit
    # is the worst across refs. Checked under the bar, rendered after it: a `print` inside
    # the loop would be redrawn over.
    refs = [norm_ref(r) for r in page_refs(a) or _in_tei(a.root)]
    with held(), Pages(a.root, len(refs)) as run, progress("checking") as tick:
        reps = run.check(refs, schema=a.schema, behind=True, tick=tick)
    worst = 0
    for ref, rep in zip(refs, reps, strict=True):
        worst = max(worst, _render_gate(a, rep, ref if len(refs) > 1 else None))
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


def run_figrefs(a) -> int:
    from ..web import stores
    from ..web.edition import figref_census

    refs = page_refs(a) or stores.text_leaves(a.root)
    with progress("censusing") as tick:
        rep = figref_census(a.root, refs, tick=tick)
    rows = rep["rows"]
    shown = [r for r in rows if not a.refused or r["state"] != "link"]
    if a.limit > 0:
        shown = shown[:a.limit]
    if shown or a.json:                  # `--json` has the key whether or not it has rows
        out(a, shown, name="figrefs")
    # The counts are over every mark, never over what `--refused` or `--limit` listed.
    out(a, rep["counts"], name="counts", heading=True)
    print(f"{len(rows)} mark(s) on {rep['pages']} page(s)"
          + (f", {len(shown)} shown" if len(shown) != len(rows) else ""),
          file=sys.stderr)
    return 0
