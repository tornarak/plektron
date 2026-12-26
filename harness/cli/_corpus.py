"""`harness corpus` — the whole-corpus gates, and the census across every store.

An action lands here only if no single store's own verb can answer it. Not a
miscellaneous bin.
"""
from __future__ import annotations

import sys
from pathlib import Path

from ..layout import stem, stem_for
from ..mets import ALTO_STORES, write_mets
from ..normalize import convert, scan
from ..pipeline import EXEMPT_STAGE, STAGES
from ..render import progress
from ._common import (
    action,
    add_all,
    arg,
    group,
    opt,
    out,
    page_refs,
    refs_arg,
    verdict,
)


def register(cli):
    g = group(cli, "corpus", "whole-corpus gates — encoding and spacing "
              "conformance, and the figure-track reconciliation",
              section="Whole-corpus")

    p = action(g, "normalize", run_normalize,
               help="NFD conformance, §2.9 spacing, and the lookalike "
               "census across every corpus store. Reports by default and exits 1 on "
               "drift; --commit writes the fixes")
    # A mixed positional list: a `PP-NNN` ref, or a path. A ref's shape is closed
    # (`refs.parse_ref`), so the two never collide.
    arg(p, "target", metavar="REF|PATH", nargs=-1, required=False)
    p.help += ("\n\nREF|PATH: a page ref (PP-NNN), scoping to that page's files, "
               "or a file or directory path. Several may be given, and they may "
               "be mixed: `1-052 edition/authorities.json` scopes to both. For checking "
               "or converting one just-authored file without touching the "
               "other 280+.")
    add_all(p, "every file the corpus globs reach")
    opt(p, "--commit", is_flag=True,
        help="write the fixes. Required to touch any file — there is "
             "no bare-form write, scoped or not")

    p = action(g, "state", run_state,
               help="where each page has got to, across every store at once — "
               "scanned, zoned (mz/gt), OCR'd (mz/gt), proposed, decided, "
               "generated. `stage` is the furthest rung reached and `skipped` the "
               "rungs below it that are not, so a page that took a route the "
               "pipeline no longer offers is visible rather than summarised away")
    refs_arg(p, all_="every scan in scans/, whether or not any store holds it")
    opt(p, "--context", metavar="SPEC",
        help="also report the pages around the ones named, by scan index within "
             "the same part: N each way, +N ahead, -N behind, -N+M both. Counts "
             "are inclusive and neighbours come from scans/, so a gap in the "
             "sequence is stepped over and a window never runs past a part's "
             "end or across into the next one. Ignored with --all, which is "
             "already every page")
    opt(p, "--stage", "stage", multiple=True, metavar="NAME",
        help="only pages at this rung (repeatable). One of: absent, "
             + ", ".join((*STAGES, EXEMPT_STAGE)))
    opt(p, "--next", "next_", multiple=True, metavar="STEP",
        help="only pages waiting on this step, as the `next` column names it "
             "(repeatable): `--next 'ocr predict'`; `(editor)` may be left off")
    opt(p, "--skipped", is_flag=True,
        help="only pages that missed a rung below the one they reached")
    opt(p, "--tally", is_flag=True,
        help="counts per rung instead of the rows. Every rung is listed, "
             "including the empty ones — a rung nothing has reached and one "
             "everything has passed are different facts")
    opt(p, "--refs", is_flag=True,
        help="the bare ref list instead of the rows, in scan order — a "
             "worklist to hand a dispatch loop. Refused with --tally, which "
             "reports no refs to list")
    opt(p, "--limit", type=int, default=None, metavar="N",
        help="report at most N rows, taken from the front of the scan order. "
             "The truncation is the caller's, named at the call site, so it is "
             "not the silent kind. Refused with --tally, where a truncated "
             "census would be a false one")

    action(g, "figures", run_figures,
           help="reconcile the figure track — gt/fig/ against itself and "
           "against the source PDF's own photographs. `missing` (a FigDesc "
           "block carrying no caption text) must be empty; a total that merely "
           "matches is not coverage, which is how two absent pages once went "
           "unnoticed by cancelling against two zone-only ones")

    action(g, "provenance", run_provenance, pageable=False,
           help="what made each mz/ file, per store — files, how many record "
           "their producer, and which producers are present. Measurement: this "
           "never gates, and an unwitnessed row is a fact about the store rather "
           "than a failure. A file whose provenance is legacy free text counts "
           "as unwitnessed, because provenance that cannot be read back is "
           "indistinguishable from none to everything except a human squinting "
           "at prose")

    # Here because every gate in the corpus reads the rules.
    p = action(g, "rules", run_rules, pageable=False,
               help="the keying rules this text is held to — its workspace's "
               "config/keying.json with its own laid over key by key — one row "
               "per entry, with the tier that set it and, for a text's own "
               "ruling, its attestation. Reads and writes nothing; exit 1 when "
               "the layers cannot be composed (a missing table, an unattested "
               "override, an orthographic base the mark is not licensed on)")
    opt(p, "--overrides", is_flag=True,
        help="only the entries this text sets or deletes, not those it inherits")

    # Any ALTO store can be exported. The store is a **positional**, as `views build
    # FARM`'s tree is, and not a `--store` flag.
    p = action(g, "mets", run_mets, pageable=False,
               help="write a METS manifest over one ALTO store — or an ordered "
               "pair, copying each page's winning file beside it — into a "
               "directory you name, for importing into eScriptorium. Built on "
               "demand and never tracked: both stores that ever held one "
               "committed beside themselves went stale under it, "
               "gt/ocr/METS.xml manifesting 20 files against 663")
    # Not a `click.Choice`: the pair form is a value the pool cannot enumerate.
    # `parse_stores` validates against the same pool and raises the usage error.
    arg(p, "store", metavar="STORE")
    p.help += ("\n\nSTORE: which ALTO store. One of: "
               + ", ".join(ALTO_STORES) + " — or a comma-joined pair such as "
               "gt/ocr,mz/ocr, the first winning per page, which is the "
               "combined export the retired ocr/ view used to serve.")
    opt(p, "--out", metavar="DIR", required=True,
        help="where to write METS.xml. Required and has no default, so this "
             "cannot land back inside a store by omission. Always named "
             "METS.xml, so two stores want two directories")


def _targets(a) -> list[Path] | None:
    """The scope: `None` for the whole corpus, else the paths the targets name.

    A token matching `PP-NNN` expands to that page's files; anything else is a path. **A
    relative path is taken against `--root`, not the cwd**, so that it and a ref beside it
    resolve against the same base.

    **A named ref covers its own `proposal.json`**, which the corpus sweep must not
    (`normalize.PATH_ONLY_GLOBS`): a proposal may be mid-authoring.
    """
    from ..refs import norm_ref, parse_ref

    # `page_refs`' two rules, written out because the targets are not all refs: exactly
    # one way of saying what to work on, and never nothing.
    if a.target and a.all:
        raise ValueError("targets and --all: name one or the other, not both")
    if not a.target and not a.all:
        raise ValueError("nothing named: give one or more PP-NNN refs or paths, "
                         "or --all for every file the corpus globs reach")
    if not a.target:
        return None
    paths: list[Path] = []
    for t in a.target:
        try:
            parse_ref(t)
        except ValueError:
            p = Path(t)
            p = p if p.is_absolute() else a.root / p
            # A ref's files need not all exist, but a typed path names one file. The
            # scoped walk intersects with the corpus globs, so a missing path would
            # contribute nothing and read as clean.
            if not p.exists():
                raise ValueError(
                    f"{t}: no such file or directory. A named path is checked "
                    "for existence because the alternative is a clean verdict "
                    "over nothing — pass a PP-NNN ref if you mean 'whichever of "
                    "this page's files exist'.") from None
            paths.append(p)
            continue
        ref = norm_ref(t)
        paths += [a.root / "gt" / d / f"{stem_for(ref, a.root)}.xml"
                  for d in ("ocr", "fig")]
        paths += [a.root / "tei" / f"{stem_for(ref, a.root)}.xml",
                  a.root / "review" / ref / "decision.json",
                  a.root / "review" / ref / "proposal.json",
                  # The page's English: the translator's last step is this fold.
                  a.root / "edition" / "translations" / f"{stem_for(ref, a.root)}.json"]
    return paths


def run_state(a) -> int:
    """The census. Never gates — it reports where pages are, not whether they pass.

    `--all` enumerates **`scans/`** and not any store, so that a page no store holds is
    still a row (`absent`). `--refs` and `--limit` are refused with `--tally`: a count
    over a truncated row set would be a false census.
    """
    from ..paths import all_scans, with_context
    from ..pipeline import survey, tally

    refs = page_refs(a)
    # `--all` is already every page, so a window over it is a no-op, not an error.
    if refs and getattr(a, "context", None):
        refs = with_context(refs, a.context, a.root)
    with progress("surveying") as tick:
        rows = survey(refs or all_scans(a.root), a.root, tick=tick)
    if a.stage:
        allowed = set(a.stage)
        unknown = allowed - {"absent", *STAGES, EXEMPT_STAGE}
        if unknown:
            raise ValueError(f"--stage {sorted(unknown)}: not a rung. "
                             "One of: absent, "
                             + ", ".join((*STAGES, EXEMPT_STAGE)))
        rows = [r for r in rows if r["stage"] in allowed]
    if a.next_:
        rows = [r for r in rows if r["next"].removesuffix(" (editor)")
                in {s.removesuffix(" (editor)") for s in a.next_}]
    if a.skipped:
        rows = [r for r in rows if r["skipped"]]
    if a.tally and (a.refs or a.limit is not None):
        raise ValueError("--tally with --refs or --limit: a tally lists no refs, "
                         "and a count over a truncated row set is a false census")
    if a.limit is not None:
        if a.limit < 1:
            raise ValueError(f"--limit {a.limit}: a row count, so at least 1")
        rows = rows[:a.limit]
    if a.tally:
        out(a, tally(rows))
    elif a.refs:
        out(a, [r["ref"] for r in rows])
    else:
        out(a, rows)
    return 0


def run_normalize(a) -> int:
    paths = _targets(a)
    if a.commit:
        with progress("converting") as tick:
            rep = convert(a.root, paths=paths, tick=tick)
        out(a, rep)
        n = len(rep["changed"])
        return verdict(a, 0, f"wrote {n} file(s)" if n else "nothing to write")

    with progress("scanning") as tick:
        rep = scan(a.root, paths=paths, tick=tick)
    # The census, then what a --commit would actually rewrite. Two tables and two bars,
    # because they are two witnesses by separate code paths: `scan` classifies characters,
    # `convert` applies the transform. Never fold one into the other.
    out(a, rep)
    with progress("checking what would change") as tick:
        would = convert(a.root, dry_run=True, paths=paths, tick=tick)
    out(a, {"would_write": len(would["changed"]),
            "files": " ".join(c["path"] for c in would["changed"]) or None},
        "would_convert")
    # Each of these is an error with no reading to adjudicate, a ruled fold included: the
    # editor has identified the sort. The lookalike census does **not** block: it is a
    # worklist needing a human ruling on what the page prints (validate's WORKLIST).
    blocking = (rep["nfd_offenders"] or rep["unlicensed_marks"]
                or rep["spacing_offenders"] or rep["fold_offenders"])
    if blocking:
        means = ("NFD drift, an unlicensed mark, §2.9 spacing or an unwritten fold — "
                 "each an error with no reading to adjudicate. --commit rewrites "
                 "what it can")
    elif would["changed"]:
        means = (f"no blocking drift; --commit would rewrite "
                 f"{len(would['changed'])} file(s)")
    else:
        means = "clean — nothing to fix, nothing to write"
    return verdict(a, 1 if blocking else 0, means)


def run_figures(a) -> int:
    from ..figures import reconcile
    with progress("reconciling") as tick:
        rep = reconcile(a.root, tick=tick)
    out(a, rep)
    # Gates on `missing`, never on the counts: a total can match while wrong in two
    # compensating directions.
    return 1 if rep["missing"] else 0


def run_provenance(a) -> int:
    """The provenance census. **Always exits 0**: measurement never gates."""
    from ..provenance import census
    out(a, census(a.root))
    return 0


def run_rules(a) -> int:
    from ..keying import KeyingError, table_rows

    try:
        rows = table_rows(a.root)
    except KeyingError as e:
        print(f"keying rules: {e}", file=sys.stderr)
        return 1
    if a.overrides:
        rows = [r for r in rows if r["tier"] != "workspace"]
    out(a, rows, name="rules")
    print(f"{len(rows)} entr{'y' if len(rows) == 1 else 'ies'}, "
          f"{sum(r['tier'] != 'workspace' for r in rows)} set by this text",
          file=sys.stderr)
    return 0


def run_mets(a) -> int:
    # `write_mets` raises on an empty store, a usage error and not a gate: every `mz/`
    # tree is derived, so a clone may not hold it.
    from ..mets import parse_stores
    out(a, write_mets(parse_stores(a.store), a.out, a.root, stem=stem(a.root)))
    return 0
