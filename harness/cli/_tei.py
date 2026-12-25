"""`harness tei` — the edition's TEI, the rulings it joins, and the seam state.

The group's domain is `tei/`, which the generator writes and nothing else does
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass"): how a
page is built (`generate`), what it joins and what is still unanswered
(`blocks`, `rulings`), what gates it (`validate`, `header`), what names the
elements inside it (`ids`), and what crosses a page boundary (`seam`, `state`,
`ledger`).
"""
from __future__ import annotations

from pathlib import Path

import click

from .. import lookup
from ..context import build_context
from ..emit import emit_lines
from ..entities import load as load_entities
from ..generate import Unready, generate
from ..ids import fix_page as fix_ids
from ..layout import stem_for
from ..parallel import ptrack
from ..render import mode, progress, report, rule
from ..state import build_ledger, entry_state, ledger_rows
from ..validate import check_corpus_header, validate
from ._common import (
    REF_HELP,
    action,
    arg,
    group,
    opt,
    out,
    out_per_ref,
    page_refs,
    refs_arg,
    require_exactly_one,
)


def register(cli):
    g = group(cli, "tei", "the edition's TEI: built by rule from the stores "
              "and their rulings, the gates on it, structural ids, and the "
              "seam state",
              sections=("The edition", "Structure", "Seam state"),
              section="The passes")

    p = action(g, "context", run_context, section="The edition",
               help="the whole per-page contract, on stdout — seam state, ToC "
               "neighbourhood, figure zones and their captions, OCR line ids, "
               "detector flags: everything about the page not in its tei/ file, "
               "and what `tei validate` checks the page against. Deterministic "
               f"and precomputed"
               f"\n\nPP-NNN: {REF_HELP}.")
    # **Singular.** The payload is one page's whole contract, and every reader
    # of it reads one page.
    arg(p, "ref", metavar="PP-NNN")

    p = action(g, "generate", run_generate, section="The edition",
               help="build the edition's TEI page from gt/zones/, gt/ocr/ and the "
               "stores' rulings into tei/ — paragraph boundaries off the keyed zone "
               "labels, the folio off the running title, every ruling joined, and "
               "every judgement no store answers yet left as a comment naming "
               "itself. Written where the page built differs from the file on disk")
    refs_arg(p, all_="every page holding both gt/ocr/ and gt/zones/")

    p = action(g, "blocks", run_blocks, section="The edition",
               help="the MainZone-Other bands no ruling answers — each with the "
               "first and last line @ID and the `seen` hash a rulings/blocks.md row "
               "is written against, and its text. The generator's own list: a band "
               "the ToC or a ruling resolved is not on it. Writes nothing")
    refs_arg(p, all_="every page holding both gt/ocr/ and gt/zones/")

    p = action(g, "compounds", run_compounds, section="The edition",
               help="the first pass over compounds the print sets half in English "
               "(keˊlᴇ-husband): every hyphenated Tier-1 form with a part the "
               "English lexicon holds, that rulings/languages/compounds.md does not "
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
               "rulings/errata.md: the page keeps the print in <sic> and sets the "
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
        help="write rulings/errata.md; without it, report what would change")

    p = action(g, "transpose", run_transpose, section="The edition",
               help="rule that the print sets two consecutive lines the wrong way "
               "round, as the editor, in rulings/transpositions.md: the page keeps "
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
        help="write rulings/transpositions.md; without it, report what would change")

    action(g, "rulings", run_rulings, section="The edition",
           help="every ruling `tei generate` joins whose anchor no longer "
           "resolves — a hyphen no line-end break reaches, a note line that heads "
           "no markerless note, a form no handle is, an override whose line no "
           "longer carries its form, a block, seam, patch, erratum, transposition "
           "or occurrence ruling whose anchor is gone. Builds every generatable "
           "page in memory and asks the generator which rulings it consulted; "
           "writes nothing. Exit 1 on a dead override, erratum or transposition, "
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
    # No `--all`: `tei ledger` *is* the corpus form of this, and a second
    # spelling of one report is how two answers to one question start to drift.
    refs_arg(p)

    p = action(g, "ids", run_ids, section="Structure",
               help="check one page's structural ids against the scheme "
               "{kind}-{PP-NNN}-{ordinal}, where the ordinal is the element's "
               "position among same-kind elements in document order — so every id "
               "is recomputable from the tree alone. --commit renumbers, repairing "
               "any inbound @prev/@next from a neighbour in the same write")
    refs_arg(p, all_="every page in tei/")
    opt(p, "--commit", is_flag=True,
        help="write the canonical ids (and neighbours' pointers); "
             "without it, report what would change")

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
               "in rulings/seams.md — for a gap `tei gaps` lists. The generator "
               "writes @part on a paragraph and @next on a quotation, list or table "
               "from the ruling. Preview unless --commit")
    # No `--all`: `--continues`/`--fresh` is an assertion about *this* seam, and a
    # corpus-wide "everything continues" is not a claim anyone could mean.
    refs_arg(p, extra=" — each the page AFTER its gap, e.g. 1-100 for the "
                      "1-099/1-100 seam")
    # **Two flags under a `require_one` constraint**, declared at the parser — see
    # the `constraints=` above. Click's own `--continues/--fresh` pair was tried
    # first and rejected: it makes giving *both* legal, last one wins, where
    # argparse's required mutually-exclusive group refused. Silently preferring one
    # of two contradictory assertions about a seam is precedence standing in for
    # rejection, and this verb writes *two* pages on the strength of the answer.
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
        help="write rulings/seams.md; without it, report what would change")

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


def _schema_opt(p) -> None:
    """`--schema/--no-schema`, on by default, on both TEI gates.

    **On by default**, because the point of a conformance check is that it is not
    the thing anyone remembers to run — an invented attribute that reaches a
    hundred pages before a sweep finds it is the cost this exists to avoid. The
    library functions default it *off* instead, so the test suite does not pay
    libxml2's ~17 s `tei_all` compile on every call.

    `--no-schema` is the escape for a tight loop, and it is a real one: the
    compile dominates, where validating a page afterwards is ~0.3 ms. So a corpus
    sweep pays it once and a single page pays it whole.
    """
    opt(p, "--schema/--no-schema", "schema", default=True,
        help="also check the file is conformant TEI, against the "
             "committed data/tei_all.rng. Catches what project rules cannot — an "
             "invented attribute, a value of the wrong datatype [on]")


def run_context(a) -> int:
    out(a, build_context(a.ref, a.root))
    return 0


def _render_gate(a, rep, name: str | None = None) -> int:
    """A Report's two faces. The default is the rendered text, because a human
    reads it to decide whether to commit; `--json` is for anything consuming the
    verdict as data. The exit code is the contract either way.

    `name` is the ref, and only when several were given: under `--json` this verb
    emits one section per page, so without it the document would be N objects on
    one stream with `# 1-100` comment lines between them — which is what it was,
    and what `json.load` refused."""
    if getattr(a, "json", False):
        out(a, {"ok": rep.ok, "errors": rep.errors, "warnings": rep.warnings,
                "worklist": rep.worklist, "metrics": rep.metrics}, name)
    else:
        if name:
            print(f"# {name}" if mode(a) == "toon" else rule(name))
        print(report(rep.render(), mode(a)))
    return 0 if rep.ok else 1


def _collated(root: Path) -> list[str]:
    """Every ref with a page in `tei/`. `corpus-header.xml` drops out of its
    own accord — its stem is not a ref, and `_refs_under` skips what will not
    parse. A store rather than a farm, so an empty `tei/` answers empty."""
    from ..paths import all_refs
    return all_refs(root, "tei")


def _generatable(root: Path) -> list[str]:
    """Every page holding both inputs. The intersection, not either store alone:
    a page with zones and no ground truth is not a page this can read, and one with
    ground truth and no zones has no paragraph boundaries to honour."""
    from ..paths import all_refs
    return sorted(set(all_refs(root, "gt/ocr")) & set(all_refs(root, "gt/zones")))


def run_generate(a) -> int:
    """Report per ref. Never gates: a page it cannot build is `Unready` with the
    verb that fixes it, which is a worklist line and not a failure of this run."""
    from ..generate import stores

    refs = page_refs(a) or _generatable(a.root)
    # **Read once for the run, on `run_validate`'s reasoning and its measurement.**
    # `generate.Stores` carries the six stores that are the same on every page;
    # `build` was reading all six per page, and `entities.load` alone was 68% of
    # a full sweep. Built for a real batch only: a single ref would pay the
    # same read inside `build` either way, so hoisting it there buys nothing and
    # costs a reader the question of why it is out here.
    shared = stores(a.root) if len(refs) > 1 else None
    rows = []
    with progress("generating") as tick:
        for r in ptrack(refs, tick):
            try:
                rows.append(generate(r, a.root, shared=shared))
            except Unready as e:
                from ..generate import skipped
                rows.append(skipped(r, str(e)))
    out(a, rows)
    return 0


def run_blocks(a) -> int:
    """Measurement: always exit 0. The worklist a block ruling is written from."""
    from ..rulings import block_pending

    refs = page_refs(a) or _generatable(a.root)
    with progress("reading bands") as tick:
        rows = block_pending(a.root, refs, tick)
    out(a, rows)
    return 0


def run_compounds(a) -> int:
    """Measurement: always exit 0. The worklist a compound row is written from."""
    from ..rulings import compound_candidates
    from ..tei_html import collated

    refs = page_refs(a) or collated(a.root)
    with progress("reading compounds") as tick:
        rows = compound_candidates(a.root, refs, tick)
    out(a, rows)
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


def run_erratum(a) -> int:
    """A usage error where the row could not apply: a line that does not print
    the string once is refused here rather than written and reported dead.

    **The line is read as the edition sets it** (`generate.page_blocks`), which is
    the text the generator matches the row against: a word broken across a line
    end is whole on the line it starts on, and the line after no longer holds its
    second half («спу-» / «скающемся», 1-031)."""
    import unicodedata

    from ..generate import page_blocks
    from ..lines import page_lines
    from ..refs import norm_ref
    from ..rulings import Malformed, set_erratum

    ref = norm_ref(a.ref)
    alto = a.root / "gt" / "ocr" / f"{stem_for(ref, a.root)}.xml"
    if not alto.exists():
        raise click.UsageError(f"{ref} has no gt/ocr/ page")
    printed = unicodedata.normalize("NFD", a.printed.strip())
    ids = {r["index"]: r.get("line_id") or "" for r in page_lines(alto, a.root, ref=ref)}
    blocks, _ = page_blocks(ref, a.root)
    recs = [{"line": ids.get(i, ""), "index": i, "text": unicodedata.normalize("NFD", t)}
            for _, rows in blocks for i, t in rows]
    recs = [r for r in recs if printed in r["text"]]
    if a.line is None:
        out(a, [r | {"times": r["text"].count(printed)} for r in recs])
        return 0
    if a.corrected is None:
        raise click.UsageError("--line needs --corrected")
    rec = next((r for r in recs if r["line"] == a.line), None)
    times = rec["text"].count(printed) if rec else 0
    if times != 1:
        raise click.UsageError(f"{a.line} prints {a.printed!r} {times} times; "
                               "an erratum names a string that stands once")
    try:
        row = set_erratum(a.root, ref, a.line, a.printed, a.corrected, a.note,
                          commit=a.commit)
    except Malformed as e:
        raise click.UsageError(str(e)) from None
    out(a, [row])
    return 0


def run_transpose(a) -> int:
    """A usage error where the row could not apply: two lines that are not the
    page's, or not consecutive in its reading order, are refused here rather
    than written and reported dead."""
    from ..lines import page_lines
    from ..refs import norm_ref
    from ..rulings import Malformed, set_transposition

    ref = norm_ref(a.ref)
    alto = a.root / "gt" / "ocr" / f"{stem_for(ref, a.root)}.xml"
    if not alto.exists():
        raise click.UsageError(f"{ref} has no gt/ocr/ page")
    ids = [r.get("line_id") for r in page_lines(alto, a.root, ref=ref)]
    for line in (a.first, a.second):
        if line not in ids:
            raise click.UsageError(f"{ref} has no line {line}")
    if ids.index(a.second) != ids.index(a.first) + 1:
        raise click.UsageError(f"{a.second} is not the line after {a.first}: a "
                               "transposition swaps two consecutive lines")
    try:
        row = set_transposition(a.root, ref, a.first, a.second, a.note,
                                commit=a.commit)
    except Malformed as e:
        raise click.UsageError(str(e)) from None
    out(a, [row])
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
    if r["dead"]:
        out(a, r["dead"], "dead", heading=True)
    if r["moved"]:
        out(a, r["moved"], "moved", heading=True)
    if r["unbuilt"]:
        out(a, r["unbuilt"], "unbuilt", heading=True)
    return verdict(a, 0 if r["ok"] else 1,
                   "every ruling that answers differently when dead still applies"
                   if r["ok"] else "a dead ruling answers differently from the one written")


def run_validate(a) -> int:
    # **The one action that does not pool**, because its payload is a rendered
    # report and prose does not tabulate. N reports, `# REF` separated — the shape
    # `ocr review` used to have and gave up once its payload turned out to be
    # records after all. Exit is the worst across refs.
    refs = page_refs(a) or _collated(a.root)
    # **The lexicon index, built once for the run rather than once a page.**
    # `lookup.index` walks every keyed page and costs 1.57s; `build_context` is
    # the only consumer of the `key` column it feeds, and used to rebuild it per
    # ref. Not a module cache — a cache is a property of a server, and this
    # process reads the store once and exits — just the loop hoisting its own
    # invariant, the way `lookup.resolve`/`search`/`expand` already accept `idx=`.
    #
    # Built only for a real batch. A single ref would pay the same 1.57s inside
    # `build_context` anyway, and a page with no Tier-1 terms never builds it at
    # all, so eager construction would be a regression on exactly that page.
    # Through the module rather than a bound name: `_with_keys` reaches
    # `lookup.index` by a function-local import, so a bound alias here would be
    # a second resolution path and a test spying on one would silently miss the
    # other. It did, while this was written the other way.
    with progress("indexing the corpus") as tick:
        idx = lookup.index(a.root, tick=tick) if len(refs) > 1 else None
    # The entity store, on the same terms and for a sharper reason: it was read
    # **twice per page** — once by `build_context` for `entity_hits`, once by
    # `validate` to resolve `@ref` — at 29ms a read over 461 files.
    #
    # **Unconditionally, unlike the index above.** That one is skipped for a lone
    # ref because a page with no Tier-1 terms never builds it at all, so eager
    # construction could only lose. Nothing short-circuits the store: both
    # readers reach it on every page, so even one ref reads it twice and building
    # it here makes that one. The guard that belongs on `idx` would be a
    # pessimisation here, which is the kind of symmetry worth not assuming.
    store = load_entities(a.root)
    # **Validated under the bar, rendered after it.** Every other instrumented
    # sweep builds rows and emits once, so the question never arose; this one
    # printed its payload from inside the loop, and a `rich` live display and a
    # bare `print` to stdout share a terminal badly — the frame is redrawn over
    # the report and the report scrolls the frame. Buffering costs the streaming
    # that a per-page `# REF` report otherwise gives, which is a real loss on a
    # long run and the reason the bar has to earn it: it says which page is
    # under the schema right now, which the streamed reports did not.
    reps = []
    with progress("validating") as tick:
        for r in ptrack(refs, tick):
            ctx = build_context(r, a.root, idx=idx, store=store)
            # The page's own path, built here rather than read out of `ctx`: the
            # payload carries no path to be right or wrong.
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


def run_state(a) -> int:
    with progress("reading seam state") as tick:
        rows = [(r, entry_state(r, a.root)) for r in ptrack(page_refs(a), tick)]
    out_per_ref(a, rows)
    return 0


def _write_all(a, fn) -> int:
    """`ids`: the same up-front rule as `restore`.

    With more than one ref and `--commit`, every page is previewed first —
    reporting what it would change without writing — so a page that cannot be
    repaired does not arrive with earlier pages already rewritten.
    """
    refs = page_refs(a) or _collated(a.root)
    # **Two bars for the two passes**, on `corpus normalize`'s precedent: the
    # preview is a whole second sweep of the same length, and one bar spanning
    # both would run to 100% and start again, which reads as a stall or a
    # restart rather than as the up-front check it is.
    if a.commit and len(refs) > 1:
        with progress("previewing") as tick:
            for r in ptrack(refs, tick):
                fn(r, a.root, commit=False)
    with progress("writing" if a.commit else "checking") as tick:
        rows = [(r, fn(r, a.root, commit=a.commit)) for r in ptrack(refs, tick)]
    out_per_ref(a, rows)
    return 0


def run_ids(a) -> int:
    return _write_all(a, fix_ids)


def run_seam(a) -> int:
    # Exactly one of `--continues`/`--resumes`/`--fresh` is the parser's business
    # and is declared there; by here one of them is set.
    from ..rulings import Malformed, set_seam

    ruling = "continues" if a.continues else "resumes" if a.resumes else "fresh"
    try:
        rows = [(r, set_seam(a.root, r, ruling, a.note, commit=a.commit))
                for r in page_refs(a)]
    except Malformed as e:
        raise click.UsageError(str(e)) from None
    out_per_ref(a, rows)
    return 0


def run_gaps(a) -> int:
    """Measurement: always exit 0. One rule with the generator: `seam_verdict`."""
    from ..generate import _zone_opens, seam_verdict, text_neighbour
    from ..rulings import seams
    from ..seam import OPENS_MEANS
    from ..zones import load_opens

    refs = page_refs(a) or _generatable(a.root)
    if a.edges:
        from ..rulings import seam_edges
        with progress("reading page edges") as tick:
            out(a, seam_edges(a.root, refs, tick))
        return 0
    ruled, opens = seams(a.root), load_opens(a.root).get("pages", {})
    rows = []
    with progress("judging gaps") as tick:
        for ref in ptrack(refs, tick):
            prev = text_neighbour(ref, a.root, -1)
            if prev is None:
                continue
            verdict, basis = seam_verdict(ref, a.root, ruled)
            if verdict:
                continue
            ink = (opens.get(ref) or {}).get("opens", "")
            rows.append({"ref": ref, "prev": prev, "opens": ink or "unmeasured",
                         "means": OPENS_MEANS.get(ink, "—"),
                         "label": _zone_opens(ref, a.root) or "none"})
    out(a, rows)
    return 0


def run_ledger(a) -> int:
    if a.untranscribed:
        # A work queue, not a document: bare refs pipe into xargs. Under --json
        # the same refs come back as an array — the serializer changes, the
        # payload does not, which is the rule everywhere else in this CLI and
        # used to be violated here alone.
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
