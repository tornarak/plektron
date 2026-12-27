"""`harness tei` — the edition's TEI, the rulings it joins, and the seam state.

The group's domain is `tei/`, which the generator writes and nothing else does
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass"): how a
page is built (`generate`), what it joins and what is still unanswered
(`blocks`, `rulings`), what gates it (`validate`, `header`), what names the
elements inside it (`ids`), and what crosses a page boundary (`seam`, `state`,
`ledger`).
"""
from __future__ import annotations

import sys
from pathlib import Path

import click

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
    arg,
    group,
    opt,
    out,
    out_per_ref,
    page_refs,
    prose,
    refs_arg,
    require_exactly_one,
    say_unread,
    with_key,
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

    p = action(g, "blocks", run_blocks, section="The edition",
               help="the MainZone-Other bands no ruling answers — each with the "
               "first and last line @ID and the `seen` hash a rulings/band row "
               "is written against, and its text. The generator's own list: a band "
               "the ToC or a ruling resolved is not on it. Writes nothing")
    refs_arg(p, all_="every page holding both gt/ocr/ and gt/zones/")

    p = action(g, "compounds", run_compounds, section="The edition",
               help="the first pass over compounds the print sets half in English "
               "(keˊlᴇ-husband): every hyphenated Tier-1 form with a part the "
               "English lexicon holds, that rulings/compound does not "
               "rule yet. A flag, not a verdict — Chukchi has `ran` and `Ot` too. "
               "Writes nothing")
    refs_arg(p, all_="every generated page")

    p = action(g, "patch", run_patch, section="The edition",
               help="the MainZone-Other bands a structure patch could set — each "
               "band's patch in tei/patches/ and whether the generator spliced it, "
               "and its draft in review/PP-NNN/patches/, checked the same way: it "
               "loads, and its text is the band's with nothing the generator marked "
               "cut in two. --by writes a skeleton draft for each band with none; "
               "--commit installs each draft that passes. Exit 1 on a refused draft")
    refs_arg(p, all_="every page holding both gt/ocr/ and gt/zones/")
    opt(p, "--by", type=str, default=None, metavar="WHO",
        help="write a skeleton draft for each band holding neither a spliced "
             "patch nor a draft, as `ed` or `model:NAME` — a refused patch's file "
             "is copied for revision [none]")
    opt(p, "--commit", is_flag=True,
        help="install each draft that passes into tei/patches/ and remove it "
             "from review/; a model's at proposed only")

    p = action(g, "erratum", run_erratum, section="The edition",
               help="correct the source's own misprint, as the editor, in "
               "rulings/misprint: the page keeps the print in <sic> and sets the "
               "correction in <corr>, and the reading view gives the print in a "
               "lettered note. Without --line, lists the page's lines that print "
               "the string, with their @ID. Preview unless --commit")
    arg(p, "ref", metavar="PP-NNN")
    opt(p, "--printed", type=str, required=True, metavar="TEXT",
        help="the string as the page prints it; it must stand once on the line")
    opt(p, "--line", type=str, default=None, metavar="ID",
        help="the line's ALTO @ID; omitted, the lines printing the string are "
             "listed [none]")
    opt(p, "--corrected", type=str, default=None, metavar="TEXT",
        help="what it should read; required with --line")
    opt(p, "--note", type=str, default="", metavar="TEXT",
        help="why, for the editor; the reader sees the print, not this [none]")
    opt(p, "--commit", is_flag=True,
        help="write rulings/misprint; without it, report what would change")

    p = action(g, "transpose", run_transpose, section="The edition",
               help="rule that the print sets two consecutive lines the wrong way "
               "round, as the editor, in rulings/line_swap: the page keeps "
               "the print's order, each line in a <seg>, with a <listTranspose> "
               "giving the reading order, and the reading view sets the lines in "
               "that order with a lettered note giving the print's. Preview unless "
               "--commit")
    arg(p, "ref", metavar="PP-NNN")
    opt(p, "--first", type=str, required=True, metavar="ID",
        help="the ALTO @ID of the line the print sets above")
    opt(p, "--second", type=str, required=True, metavar="ID",
        help="the ALTO @ID of the line the print sets below it, which the text "
             "reads first")
    opt(p, "--note", type=str, default="", metavar="TEXT",
        help="why, for the editor [none]")
    opt(p, "--commit", is_flag=True,
        help="write rulings/line_swap; without it, report what would change")

    action(g, "rulings", run_rulings, section="The edition",
           help="every ruling `tei generate` joins whose anchor no longer "
           "resolves — a hyphen no line-end break reaches, a note line that heads "
           "no markerless note, a form no handle is, a ruling on a place whose line no "
           "longer carries its form, a band, page join, patch, misprint, line swap "
           "or entity link whose anchor is gone. Builds every generatable "
           "page in memory and asks the generator which rulings it consulted; "
           "writes nothing. Exit 1 on a dead ruling on a place, misprint or line swap, "
           "which answer differently rather than ask again")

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

    p = action(g, "gaps", run_gaps, section="Seam state",
               help="the gaps between text pages that neither the two witnesses "
               "nor a ruling settle — the measured first-line indent "
               "(data/opens.json) and the zone label disagree, or only the label "
               "speaks and it says continued. Each row is the page after the gap, "
               "its predecessor, and both witnesses. Measurement: always exit 0")
    refs_arg(p, all_="every page holding both gt/ocr/ and gt/zones/")
    opt(p, "--edges", is_flag=True,
        help="instead, every gap, settled or not, with the band the page before "
             "closes on and the page after opens on — MainZone-Other by what the "
             "generator resolved it to — the verdict and its basis, and whether "
             "both sides are bands the witnesses read")

    p = action(g, "seam", run_seam, section="Seam state",
               constraints=(require_exactly_one("continues", "resumes", "fresh"),),
               help="rule whether an element runs across the gap BEFORE this page, "
               "in rulings/page_join — for a gap `tei gaps` lists. The generator "
               "writes @part on a paragraph and @next on a quotation, list or table "
               "from the ruling. Preview unless --commit")
    # No `--all`: `--continues`/`--fresh` is an assertion about *this* seam.
    refs_arg(p, extra=" — each the page AFTER its gap, e.g. 1-100 for the "
                      "1-099/1-100 seam")
    # Separate flags under the constraint above, never click's own `--continues/--fresh`
    # pair, which makes giving *both* legal, last one wins.
    opt(p, "--continues", is_flag=True,
        help="an element carries across: this page opens mid-element")
    opt(p, "--resumes", is_flag=True,
        help="an element carries across and this page opens a new unit of it: a "
             "list at its next item, a table at its next row, a quotation at a "
             "new paragraph")
    opt(p, "--fresh", is_flag=True,
        help="clean break: this page opens a new element")
    opt(p, "--note", type=str, default="", metavar="TEXT",
        help="why — a ruling overrides the witnesses, so it says what the page "
             "shows; required")
    opt(p, "--commit", is_flag=True,
        help="write rulings/page_join; without it, report what would change")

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

    A full build also lists the rulings no page reached (`tei rulings`, which gates)."""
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
        _dead_and_moved(a, unreached(a.root, refs, used, []))
    return 1 if unready else 0


def _dead_and_moved(a, r: dict) -> None:
    """The rulings no page reached, and those whose text has changed since."""
    if r["dead"]:
        # A row names its anchor in `key`; the form in it, where it has one, comes last.
        from ..names import key_of
        forms = {"language": 1, "language_here": 2, "entity_link": 3}
        out(a, [{**d, "names": key_of(d["key"].split(" ", forms[d["kind"]] - 1)[-1], a.root)
                 if d["kind"] in forms else ""} for d in r["dead"]], "dead", heading=True)
    if r["moved"]:
        out(a, r["moved"], "moved", heading=True)


def run_blocks(a) -> int:
    """Measurement: always exit 0. The worklist a block ruling is written from."""
    from ..rulings import bands_pending

    refs = page_refs(a) or _generatable(a.root)
    with progress("reading bands") as tick:
        rows, notes = bands_pending(a.root, refs, tick)
    out(a, rows, "bands")
    out(a, notes, "notes with no marker")
    return 0


def run_compounds(a) -> int:
    """Measurement: always exit 0. The worklist a compound row is written from."""
    from ..rulings import compound_candidates
    from ..tei_html import readable

    refs = page_refs(a) or readable(a.root)
    with progress("reading compounds") as tick:
        rows = compound_candidates(a.root, refs, tick)
    out(a, with_key(rows, a.root))
    return 0


def run_patch(a) -> int:
    """Exit 1 where a draft is refused: it is the gate a draft passes to enter
    the store. A refused *installed* patch is `tei rulings`' report."""
    from ..patch import report
    from ..rulings import _BY, Malformed
    from ._common import verdict

    if a.by is not None and not _BY.fullmatch(a.by):
        raise click.UsageError(f"--by {a.by!r}: `ed`, or `model:NAME`")
    refs = page_refs(a) or _generatable(a.root)
    try:
        with progress("reading bands") as tick:
            rows = report(a.root, refs, by=a.by, commit=a.commit, tick=tick)
    except Malformed as e:
        out(a, [{"error": str(e)}], "errors", heading=True)
        return verdict(a, 1, "a patch in tei/patches/ does not load")
    out(a, rows)
    bad = [r for r in rows if r["check"] not in ("", "ok")]
    return verdict(a, 1 if bad else 0,
                   f"{len(bad)} draft(s) refused" if bad else "every draft passes")


def _ruled(a, table: str, rows: list[dict]) -> list[dict]:
    """The editor's rows put in the rulings database; a refusal is a usage error."""
    from .. import rulings_db as db
    from ..rulings import Malformed
    try:
        return [db.rule(a.root, table, r, commit=a.commit) for r in rows]
    except Malformed as e:
        raise click.UsageError(str(e)) from None


def run_erratum(a) -> int:
    """A usage error where the row could not apply: a line that does not print
    the string once is refused here rather than written and reported dead."""
    from ..refs import norm_ref
    from ..rulings_db import misplaced, misprint_lines

    ref = norm_ref(a.ref)
    if not (a.root / "gt" / "ocr" / f"{stem_for(ref, a.root)}.xml").exists():
        raise click.UsageError(f"{ref} has no gt/ocr/ page")
    # What is ruled on an earlier row is still named as the print has it.
    printed = prose(a, a.printed.strip(), "--printed",
                    line=(ref, a.line) if a.line else None)
    if a.line is None:
        out(a, misprint_lines(a.root, ref, printed))
        return 0
    if a.corrected is None:
        raise click.UsageError("--line needs --corrected")
    row = {"line": a.line, "printed": printed,
           "corrected": prose(a, a.corrected.strip(), "--corrected", allowed=printed),
           "note": prose(a, a.note, "--note", allowed=printed)}
    if why := misplaced(a.root, "misprint", row):
        raise click.UsageError(why)
    got = _ruled(a, "misprint", [row])
    out(a, [{"ref": ref, **r, "was": r["was"]["corrected"] if r["was"] else ""} for r in got])
    return 0


def run_transpose(a) -> int:
    """A usage error where the row could not apply: two lines that are not the
    page's, or not consecutive in its reading order, are refused here rather
    than written and reported dead."""
    from ..refs import norm_ref, ref_of_line
    from ..rulings_db import misplaced

    ref = norm_ref(a.ref)
    if not (a.root / "gt" / "ocr" / f"{stem_for(ref, a.root)}.xml").exists():
        raise click.UsageError(f"{ref} has no gt/ocr/ page")
    row = {"first": a.first, "second": a.second, "note": prose(a, a.note, "--note")}
    if other := next((n for n in (a.first, a.second) if ref_of_line(n) not in ("", ref)), ""):
        raise click.UsageError(f"{ref} has no line {other}")
    if why := misplaced(a.root, "line_swap", row):
        raise click.UsageError(why)
    got = _ruled(a, "line_swap", [row])
    out(a, [{"ref": ref, **r, "was": bool(r["was"])} for r in got])
    return 0


def run_rulings(a) -> int:
    """Corpus-wide by nature: a ruling is consulted on whichever page reaches it,
    so a scope narrower than every generatable page would read live rows as dead."""
    from ..rulings import Malformed, dead
    from ._common import verdict

    refs = _generatable(a.root)
    try:
        with progress("consulting") as tick:
            r = dead(a.root, refs, tick)
    except (Malformed, ValueError) as e:
        out(a, [{"error": str(e)}], "errors", heading=True)
        return verdict(a, 1, "a ruling table does not parse")
    out(a, r["summary"])
    _dead_and_moved(a, r)
    if r["unbuilt"]:
        out(a, r["unbuilt"], "unbuilt", heading=True)
    return verdict(a, 0 if r["ok"] else 1,
                   "every ruling that answers differently when dead still applies"
                   if r["ok"] else "a dead ruling answers differently from the one written")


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


def run_seam(a) -> int:
    # The parser has made sure exactly one of the three is set.
    ruling = "continues" if a.continues else "resumes" if a.resumes else "fresh"
    refs, note = page_refs(a), prose(a, a.note, "--note")
    got = _ruled(a, "page_join", [{"page": r, "ruling": ruling, "note": note} for r in refs])
    out_per_ref(a, [(r, {"ref": r, **row, "was": row["was"]["ruling"] if row["was"] else ""})
                    for r, row in zip(refs, got, strict=True)])
    return 0


def run_gaps(a) -> int:
    """Measurement: always exit 0. One rule with the generator: `seam_verdict`."""
    from ..generate import _zone_opens, seam_verdict, text_neighbour
    from ..seam import OPENS_MEANS
    from ..text import book
    from ..zones import load_splits

    refs = page_refs(a) or _generatable(a.root)
    if a.edges:
        from ..rulings import seam_edges
        with progress("reading page edges") as tick:
            out(a, seam_edges(a.root, refs, tick))
        return 0
    text, splits = book(a.root), load_splits(a.root)
    rows = []
    with progress("judging gaps") as tick:
        for ref in ptrack(refs, tick):
            prev = text_neighbour(ref, a.root, -1, splits)
            if prev is None:
                continue
            verdict, basis = seam_verdict(ref, a.root, text)
            if verdict:
                continue
            ink = (text.opens.get(ref) or {}).get("opens", "")
            rows.append({"ref": ref, "prev": prev, "opens": ink or "unmeasured",
                         "means": OPENS_MEANS.get(ink, "—"),
                         "label": _zone_opens(ref, a.root, text) or "none"})
    out(a, rows)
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
