"""`harness edition` — the reading view over the edition's TEI and the encyclopedia.

Its own group because it spans stores: the page, the entities it links, and the raster it
was read from.
"""
from __future__ import annotations

import sys

import click

from .. import edition_ui
from ..detectors import suggest_native_forms
from ..ipa import rows as ipa_rows
from ..layout import site_base
from ..render import progress
from ._common import (
    JOBS_HELP_CRAWL,
    action,
    add_jobs,
    arg,
    group,
    opt,
    out,
    page_refs,
    refs_arg,
    say_unread,
)


def register(cli):
    g = group(cli, "edition",
              "the reading view: the edition's TEI in two columns with a stack of "
              "entity, note and scan cards beside it, plus the encyclopedia and "
              "its audit queue")

    p = action(g, "serve", run_serve, pageable=False,
               help="open the reading view in a browser: every page `tei "
               "generate` has built into tei/. Changing an "
               "entry here writes `edition/entities/` without `--commit`, as the other "
               "editors write their stores: the click is the human act, the "
               "store is tracked, and git is the witness. Every write is "
               "refused if `entity check` would fail on the result. Blocks "
               "until the page or ctrl-c stops it")
    opt(p, "--port", type=int, default=edition_ui.PORT, metavar="N",
        help=f"the port to bind on 127.0.0.1 [{edition_ui.PORT}]")
    opt(p, "--no-open", is_flag=True,
        help="do not open a browser; print the URL and wait. For a headless "
             "run, and for the tests")


    p = action(g, "build", run_build,
               help="write the reading view to OUT as a static site — every "
               "page a reader can reach from the index, the bare fragments the "
               "stack and the previews fetch, the scans, crops and speech they "
               "load, and a stub that forwards for every redirect. Rendered by "
               "the same routes `edition serve` mounts, so the site is the "
               "served output and not a second rendering of it. Search and the "
               "entry buttons are left out: a host serves files. OUT is "
               "cleared first. Exit 1 on a link that answers with no page, two "
               "addresses landing on one file, or a store entry nothing links "
               "to")
    arg(p, "out", metavar="OUT")
    opt(p, "--base", metavar="PATH",
        help="the path the site will be served under, which every link "
             "names [/workspace/text, from the folders]")
    add_jobs(p, processes=True, help=JOBS_HELP_CRAWL)

    p = action(g, "epub", run_epub,
               help="make the text's EPUB, tei/STEM.epub, out of the joined book (`tei "
               "book`): a file a chapter with its footnotes, the pictures, the editor's "
               "notices, the encyclopedia, the lexicon and an index of places. Whether "
               "the site offers it is project.json's `epub`. EPUBCheck is the gate: a file it faults is "
               "not written, nor is one where it is not installed, and either exits 1")
    opt(p, "--text", metavar="LANG",
        help="one of the files a translated text has: `en`, its English; its own language, "
             "`ru`; or `ru-en`, each paragraph with its English under it [all of them]")
    opt(p, "--out", metavar="FILE",
        help="where to write it [tei/STEM.epub, or tei/STEM-LANG.epub for each]")

    p = action(g, "pdf", run_pdf,
               help="make the text's PDF, tei/STEM.pdf, out of the joined book (`tei book`): "
               "the printed book page for page and line for line, its links, and the "
               "edition's own pages after its last. Only a text whose project.json says "
               "`pdf`, and the site offers none. It is read back, and a file that lost a "
               "letter or has a link that lands nowhere is not written: exit 1, as where "
               "the Brill typeface is not installed")
    opt(p, "--out", metavar="FILE", help="where to write it [tei/STEM.pdf]")

    p = action(g, "runs", run_runs, pageable=False,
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


    p = action(g, "ipa", run_ipa,
               help="imputed IPA for a keyed native form, as its card shows it. "
               "**The table is a rule "
               "table and nothing here is evidence** — it reads no scan, settles "
               "no glyph, and is a pronunciation sketch of a form a human already "
               "keyed. Rows are graded: `myth` is Bogoras's own account of his "
               "notation in the front matter to *Chukchee Mythology*, `key` is the "
               "printed key at Part 1 p. 10 for the unmarked ASCII sorts it does "
               "not reach. A form containing a sort with no row, or the "
               "undecidable U+0027, or a letter of another script, comes back "
               "`partial` with the characters named and no IPA, rather than "
               "carrying them across. Reports; never gates"
               "\n\nFORM: a keyed form, NFD or not; several are several rows")
    arg(p, "forms", nargs=-1, required=False, metavar="FORM")
    opt(p, "--all", "every_form", is_flag=True,
        help="every native form in restored gt/ocr/ instead of the named ones — "
             "the coverage report, which is what says whether the table reaches "
             "the corpus [off]")
    opt(p, "--partial", is_flag=True,
        help="only the forms that did not resolve, which is the worklist "
             "the table is extended from [off]")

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

    p = action(g, "figrefs", run_figrefs,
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


def run_build(a) -> int:
    from pathlib import Path

    from ..web.build import build

    with progress("building") as tick:
        site = build(a.root, Path(a.out), base=a.base or site_base(a.root),
                     jobs=a.jobs, tick=tick)
    sections: dict[str, int] = {}
    for rel in site.files.values():
        top = rel.split("/")[0] if "/" in rel else "/"
        if top == "partial":
            top = "/".join(rel.split("/")[:2])
        sections[top] = sections.get(top, 0) + 1
    out(a, [{"section": k, "files": n} for k, n in sorted(sections.items())],
        name="written")
    if site.rows:
        out(a, [{"url": r["url"], "why": r["why"], "from": " ".join(r["from"])}
                for r in site.rows], name="refused", heading=True)
    # stderr, so `--json` stays one document.
    print(f"{len(site.files)} file(s) written to {a.out} under "
          f"{site.base or '/'}, {len(site.rows)} refused", file=sys.stderr)
    if site.worker_log.get("stderr_lines"):
        print(f"the workers wrote {site.worker_log['stderr_lines']} line(s) to "
              f"stderr: {site.worker_log['stderr_log']}", file=sys.stderr)
    say_unread(a.root)
    return 1 if site.rows else 0


def run_epub(a) -> int:
    from pathlib import Path

    from .. import tei_book
    from ..atomic import write_atomic
    from ..epub import make, package
    texts = make.texts(a.root) if a.text is None else (a.text,)
    if a.out and len(texts) > 1:
        print(f"--out names one file, and this text has {len(texts)}: say which with "
              f"--text ({', '.join(texts)})", file=sys.stderr)
        return 2
    rows, left = [], []
    try:
        make.ready(a.root, texts)
        with progress("making") as tick:
            book = tei_book.build(a.root, tick)
        for text in texts:
            data, counts, left = make.make(a.root, book=book, text=text)
            path = Path(a.out) if a.out else a.root / "tei" / make.file_name(a.root, text)
            write_atomic(path, data)
            rows.append({"file": str(path), **counts})
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    for row in rows:
        out(a, row, name="epub")
    if left:
        out(a, left, name="left", heading=True)
    if (most := max(r["megabytes"] for r in rows)) > package.MEANT:
        print(f"{most} MB, and it is meant to stay under {package.MEANT}: "
              "`SIDE`, `ENTRY_SIDE` and `QUALITY` in harness/epub/package.py set the "
              "pictures' size", file=sys.stderr)
    return 0


def run_pdf(a) -> int:
    from pathlib import Path

    from ..atomic import write_atomic
    from ..layout import stem
    from ..pdf.make import make
    path = Path(a.out) if a.out else a.root / "tei" / f"{stem(a.root)}.pdf"
    try:
        with progress("making") as tick:
            data, counts, left, tight = make(a.root, tick)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    write_atomic(path, data)
    out(a, {"file": str(path), **counts}, name="pdf")
    if tight:
        out(a, [{"page": leaf, "ems": by, "line": words} for leaf, by, words in tight],
            name="tight", heading=True)
    if left:
        out(a, left, name="left", heading=True)
    return 0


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


def run_ipa(a) -> int:
    if a.every_form:
        with progress("reading the corpus") as tick:
            forms = [r["form"] for r in suggest_native_forms(a.root, tick)]
    else:
        forms = list(a.forms)
    if not forms:
        raise click.UsageError("name a FORM, or --all for every native form in gt/ocr/")
    rows = ipa_rows(forms)
    scope = {"forms": len(rows),
             "complete": sum(r["state"] == "complete" for r in rows),
             "partial": sum(r["state"] == "partial" for r in rows)}
    if a.partial:
        rows = [r for r in rows if r["state"] == "partial"]
    out(a, [scope], name="scope")
    out(a, rows, name="forms", heading=True)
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


def run_serve(a) -> int:
    from .. import speech, tei_html
    from ..entities import load
    from ..web import Sessions
    from ..web import serve as web

    # The four tools share a process, so if one is already up this hands it the
    # session and opens a tab rather than failing on a held port.
    joined = web.handoff("edition", {}, port=a.port, root=a.root)
    if joined:
        print(f"edition -> {joined}   (joined the running server)")
        if not a.no_open:
            import webbrowser

            webbrowser.open(joined)
        return 0

    counts = f"  {len(tei_html.readable(a.root))} page(s)"
    banner = [f"edition: {web.url_for('edition', port=a.port)}",
              f"{counts}, {len(load(a.root))} entities",
              # Probed once at startup, so a host without espeak-ng says so here.
              f"  speech: {speech.probe()}",
              "  ctrl-c to stop"]
    web.serve("edition", a.root, Sessions(root=a.root), banner=banner,
              open_browser=not a.no_open,
              ports={"edition": a.port} if a.port else None)
    return 0
