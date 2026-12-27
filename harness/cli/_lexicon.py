"""`harness lexicon` — the edition lexicon, its reports, and the gloss dictionary.

**The reports** are frequency arms over restored ground truth in `gt/ocr/`, plus
`glosses`, which reads `tei/`. They are report-only and exit 0. `conflicts` is the only
one that consults a *ruling*, `config/marks_exempt.json`; it is not beside `proposal
marks` because what may be exempted is the corpus's spelling, never a reader's.

**The store** is `new` / `check` / `show` / `ratify` / `link`, over `edition/lexicon/`.
An entry holds what an editor wrote and nothing else: the rest of a card (the
pronunciation, the attesting pages, the glosses the book prints) is derived on every
load. See `harness/lexicon.py`.
"""
from __future__ import annotations

import click

from .. import lexicon as lex
from ..detectors import (
    digraph_frequency,
    mark_base_frequency,
    suffix_frequency,
    suggest_lexicon,
    suggest_native_forms,
)
from ..ids import glossary
from ..ipa import rows as ipa_rows
from ..lookup import search
from ..marks import gt_conflicts
from ..render import progress
from ._common import action, arg, group, opt, out, page_refs, refs_arg, verdict, with_key


def register(cli):
    g = group(cli, "lexicon", "the edition lexicon — one entry per Tier-1 form "
              "an editor has written a note about — plus the frequency reports "
              "over the native corpus and the term<->gloss dictionary from "
              "tei/",
              section="Apparatus and reports")
    add = lambda name, fn, **kw: action(g, name, lambda a: _emit(a, fn), **kw)

    p = action(g, "misses", run_misses,
               help="frequency-ranked lexicon_miss tokens across every "
               "OCR'd page, for bulk approval — a proper noun into edition/entities/, "
               "anything else into config/lexicon_extra.txt. Both suppress "
               "lexicon_miss and nothing else, and a Tier-1 form in either is "
               "inert by construction, since the detector only ever tests ASCII "
               "components. `suppressed` names what the entity store already "
               "accounts for, so the second source is never a silent one. "
               "`--common` asks the other question: the dictionary accounts for "
               "every proper noun English happens to spell as a word — `Wolf`, "
               "`Frost`, `Bering` — which is the class of entity candidate this "
               "report is blindest to, so that flag drops it")
    opt(p, "--common", type=click.IntRange(min=0), is_flag=False,
        flag_value=1000, default=None, metavar="N",
        help="report every token the corpus prints instead of the dictionary "
             "misses, less the N commonest word forms and less what edition/entities/ "
             "accounts for. The stoplist is the corpus's own frequency table "
             "and not an imported list, N is a request rather than a count — "
             "the cut lands on a frequency boundary so a tie is never split by "
             "alphabet — and the least frequent words it swallowed are printed "
             "back as `boundary`, which is what says whether N was well chosen. "
             "Folds an English possessive onto the name it is made from, and "
             "moves a row whose every occurrence opens a sentence *and* whose "
             "form the dictionary carries into `sentence_heads` — both "
             "conditions, since either alone loses a real name silently. "
             "Bare, it means 1000 [off]")

    action(g, "native", lambda a: _emit(a, suggest_native_forms, "form"),
        help="invert: the most frequent native (Tier-1) word forms "
            "in restored gt/ocr/, for spotting a likely misspelling by "
            "comparison rather than by dictionary")

    add("marks", mark_base_frequency,
        help="bare-vs-marked frequency per base letter across the "
            "native corpus — e.g. is a bare g or a dotted g̣ the more likely "
            "reading, prior to opening the raster")

    add("suffixes", suffix_frequency,
        help="weighted suffix frequency (length 2-8) over the "
            "native corpus, diacritics and stress marks stripped before counting")

    add("digraphs", digraph_frequency,
        help="weighted digraph/trigraph frequency over the native "
            "corpus, with marks and the corpus's own top suffixes stripped first "
            "so stems aren't drowned by the suffix family repeating itself")

    action(g, "conflicts", lambda a: _emit(a, gt_conflicts, "form"),
        help="one word spelled two ways in gt/ocr/ — the ground-truth arm "
            "of `proposal marks`' conflict check, corpus-wide. Rows are one per "
            "(fold, form, page) and carry the line numbers, so a fold is a "
            "worklist rather than a notification. Where the book itself sets a "
            "word two ways, a ruling goes in config/marks_exempt.json scoped to "
            "the fold and the pages it was read on; a ruled row still appears, "
            "flagged and carrying its reason, and an entry whose conflict no "
            "longer occurs reports as stale. Nothing here is exempted in "
            "`proposal marks`: a proposal records what a reader wrote, and that "
            "is the measurement rather than a defect to silence")

    p = action(g, "pending", run_pending,
            help="the Tier-1 forms no language ruling, override or ratified alias "
            "covers yet, each with every line it stands on (with its neighbours), "
            "its page, line @ID and chapter — the language pass's worklist, in "
            "batches of --size forms in the order they first occur")
    refs_arg(p, all_="every page gt/ocr/ holds")
    opt(p, "--size", type=int, default=50, metavar="N",
        help="forms per batch [50]")
    opt(p, "--batch", type=int, default=None, metavar="K",
        help="emit batch K only, 1-based; the summary counts them all [all]")
    opt(p, "--glosses", is_flag=True,
        help="the gloss pass's worklist instead, by word: the ruled native "
        "forms with neither gloss nor gloss-note on their row or their word's, "
        "a spelling's lines under its word, two lines either side, each with "
        "its row's lang, status and note")

    p = action(g, "propose", run_propose,
            help="merge language-pass and gloss-pass batch files — the store's "
            "tables, one reader's each, told apart by header — into "
            "rulings/languages/, at `proposed`. Refused whole on a malformed or "
            "`ratified` row, a form already ruled, or a gloss the book does not "
            "print. Report by default")
    arg(p, "batches", nargs=-1, required=True, metavar="FILE...")
    opt(p, "--commit", is_flag=True, help="write the rows; report otherwise")
    opt(p, "--audit", is_flag=True,
        help="also run the coordinator's nets: a `ckt` ruling on a form holding "
        "a sort rare among forms ruled Chukchee (a census of every ruling), a "
        "`ckt` ruling beside another people's name, and every quote more than "
        "three rows share")

    p = action(g, "lookup", run_lookup,
               help="a ratified native form by a typeable key, with the lines it "
               "was printed on. **The key is marked ASCII and deliberately not "
               "pretty** — `Kuluˊči` is `Kulu'c^i` — because a plain-ASCII key "
               "would spell `Kavraˊlɪt` as `kavralit` and teach an `i` that is not "
               "there, which is the corpus's largest correction family. Match is a "
               "substring of the key, the fold, the form or the key's bare "
               "reduction, so `kulu` finds it. **A word the book spells more than "
               "one way yields no key at all**, and a ruling in "
               "config/marks_exempt.json does not restore it: that ruling says the "
               "ambiguity is real. The key is what a reader writes in braces for "
               "`proposal set` to expand. Reports; never gates"
               "\n\nQUERY: any substring; several are an OR, and a page's whole "
               "unglossed vocabulary belongs in one call — `lexicon lookup kelet "
               "vairgin kulu` is one index build answering three questions, where "
               "three calls are three builds")
    # The metavar carries the arity: a caller reads it off `-h`'s usage line, and a bare
    # `QUERY` had readers looking up one form a command, an index build each.
    arg(p, "queries", nargs=-1, required=True, metavar="QUERY [QUERY ...]")
    opt(p, "--min-pages", type=int, default=1,
        help="withhold the key from a word attested on fewer pages than this. "
             "Counted per fold over all its spellings, so the floor can never hide "
             "a conflict. Defaults to 1 — a hapax the corpus adjudicated once still "
             "gets a key, because most of this vocabulary is rare and withholding "
             "one only sends a reader to retype the form by hand [1]")
    opt(p, "--context", type=int, default=2,
        help="lines of surrounding text per matched form, which is what makes a "
             "form's sense readable without opening the page [2]")
    opt(p, "--for", "for_ref", metavar="PP-NNN", default=None,
        help="the page these queries are for: each query and the forms it reached "
             "are appended to review/PP-NNN/lookups.jsonl, so what a reader asked "
             "and was told can be read back. A reader's guard refuses a lookup "
             "without it [none]")

    p = action(g, "counterpart", run_counterpart,
               help="each FORM's counterpart in the text the manifest's "
               "config/counterpart.json names (the 1900 Materials' in The "
               "Chukchee): `exact` where a spelling the table derives is a ratified "
               "form there, `near` where the letters agree once marks, an obscure "
               "vowel, a hyphen or a short ending are set aside, else `none`, with "
               "the other text's pages and the first line it is printed on. **A "
               "witness against a misreading, never a source**: a reading is "
               "keyed off the scan, and agreement with a counterpart raises no "
               "rank. What it shows is appended to review/PP-NNN/counterparts.jsonl, "
               "so the review page marks every form keyed after seeing one (the "
               "editor's ruling, 2026-11-16). Exit 2 for a text with no table"
               "\n\nPP-NNN: the page the forms are for, whose record this "
               "appends to\n\nFORM: a native form as printed; several are several "
               "rows, and a page's forms belong in one call")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "forms", nargs=-1, required=True, metavar="FORM [FORM ...]")

    p = action(g, "ipa", run_ipa,
               help="imputed IPA for a keyed native form. **The table is a rule "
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

    add("glosses", glossary,
        help="the corpus's term<->gloss pairs from tei/ — "
            "the dictionary the <gloss target> links make queryable. Pairs come "
            "from @target and never from containment, so terms nobody has linked "
            "are reported as a count rather than guessed at. `scope` is the frame "
            "the entry's gloss list supplies once as a supplied <head> and its "
            "glosses never repeat — without which “white mixed with brown” says "
            "nothing about what is white. It can arrive from the previous page: "
            "a list running across a seam carries no second head, so the scope "
            "resolves back through @prev")

    p = action(g, "new", run_new,
               help="scaffold an entry at `status: proposed`. **The identity is "
               "the form itself** — the exact string as the page sets it, NFD, "
               "with no language: a form's language is a ruling in "
               "rulings/languages/, not part of the form, so a key holding a "
               "language would leave an unruled form unaddressable. The file is "
               "named by the form's address (`addresses.lexicon_name`), the "
               "same `<stem>-<hash8>` its card is served at, so nobody names it"
               "\n\nFORM: the form, e.g. `Kuluˊči`")
    arg(p, "form", metavar="FORM")
    opt(p, "--see", metavar="FORM",
        help="another form in the store this one points at — a variant setting, "
             "a related word. **A pointer and not a claim that the two are one "
             "word**: where the book sets a word two ways that difference is a "
             "finding, and no field here overrides it")
    opt(p, "--commit", is_flag=True,
        help="write it. Without this the file is reported and not created")

    action(g, "check", run_check,
           help="the store gate: every file parses, every identity is unique, "
           "every file is named by its heading's address, and every `see:` "
           "resolves. Exit 1 on any of it. A form the handle key cannot spell "
           "is reported and never fatal: the entry is fine and has its address, "
           "and what it has not got is a typeable key")

    p = action(g, "show", run_show,
               help="whole records, the editor's note included"
               "\n\nFORM: the form as the heading sets it; several are allowed")
    arg(p, "forms", nargs=-1, required=True, metavar="FORM")

    p = action(g, "ratify", run_ratify,
               help="proposed -> ratified. The human act, and it means the note "
               "has been read against the pages the form occurs on"
               "\n\nFORM: several are allowed")
    arg(p, "forms", nargs=-1, required=True, metavar="FORM")
    opt(p, "--commit", is_flag=True, help="write the change")

    p = action(g, "link", run_link,
               help="the editor's link: FORM is the same word as OTHER, which the "
               "other text prints (`counterpart:`). The English sets OTHER beside "
               "FORM ahead of anything the correspondence table finds, marked as "
               "the editor's. Refused where OTHER is no ratified form of the other "
               "text. Creates FORM's entry where it has none"
               "\n\nFORM: the form as this text prints it\n\nOTHER: the form as "
               "the other text prints it, e.g. `Taˊn˙ñɪt`")
    arg(p, "form", metavar="FORM")
    arg(p, "other", metavar="OTHER")
    opt(p, "--commit", is_flag=True, help="write the link")


LEX_TEMPLATE = """# {form}

- status: proposed
{extra}
## editor's note

(unwritten)
"""


def _resolve_forms(a, store: dict) -> list[str]:
    """The forms named on the command line, refused up front if any is unknown."""
    forms = [lex.norm_form(str(f)) for f in a.forms]
    missing = [f for f in forms if f not in store]
    if missing:
        raise ValueError(f"no such lexicon entry: {', '.join(missing)}")
    return forms


def run_new(a) -> int:
    form = lex.norm_form(str(a.form))
    if not form:
        raise ValueError("the form is empty")
    p = lex.path_for(form, a.root)
    if p.exists():
        out(a, {"form": form, "path": str(p), "wrote": False,
                "means": "already exists"})
        return 1
    extra = f"- see: {lex.norm_form(a.see)}\n" if a.see else ""
    text = LEX_TEMPLATE.format(form=form, extra=extra)
    # Parsed before it is written, so a bad `--see` fails as a message.
    lex.parse(text, where=str(p))
    if a.commit:
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(p, "x", encoding="utf-8") as fh:
                fh.write(text)
        except FileExistsError:
            out(a, {"form": form, "path": str(p), "wrote": False,
                    "means": "already exists — written while this ran"})
            return 1
    out(a, {"form": form, "path": str(p), "wrote": bool(a.commit),
            "means": "written, status proposed" if a.commit
                     else "would write — pass --commit"})
    return 0


def run_check(a) -> int:
    try:
        r = lex.check(a.root)
    except (lex.Malformed, ValueError) as e:
        out(a, [{"error": str(e)}], "errors", heading=True)
        return verdict(a, 1, "the store does not parse")
    out(a, {k: v for k, v in r.items()
            if k not in ("unkeyable", "errors", "ok")})
    if r["unkeyable"]:
        out(a, r["unkeyable"], "unkeyable", heading=True)
    if r["errors"]:
        out(a, [{"error": e} for e in r["errors"]], "errors", heading=True)
    return verdict(a, 0 if r["ok"] else 1,
                   "the store is coherent" if r["ok"]
                   else "the store has defects; nothing was written")


def run_show(a) -> int:
    store = lex.load(a.root)
    for f in _resolve_forms(a, store):
        out(a, store[f], name=f, heading=True)
    return 0


def run_ratify(a) -> int:
    from pathlib import Path

    store = lex.load(a.root)
    rows = []
    for f in _resolve_forms(a, store):
        rec = store[f]
        if rec["status"] == "ratified":
            rows.append({"form": f, "was": "ratified", "now": "ratified",
                         "wrote": False})
            continue
        p = Path(rec["path"])
        text = p.read_text(encoding="utf-8")
        # The store's own field writer, never a substring replace: the parser accepts
        # `- status:proposed` without the space and reads fields only above the first
        # `##`, so a literal search could land in the note and ratify nothing.
        new = lex.set_status(text, "ratified", where=str(p))
        if new == text:
            raise ValueError(f"{p}: status was already `ratified` in the file "
                             f"though the store read it as {rec['status']!r}")
        if a.commit:
            p.write_text(new, encoding="utf-8")
        rows.append({"form": f, "was": "proposed", "now": "ratified",
                     "wrote": bool(a.commit)})
    out(a, rows)
    return 0


def run_link(a) -> int:
    form, other = lex.norm_form(str(a.form)), lex.norm_form(str(a.other))
    if not form or not other:
        raise ValueError("FORM and OTHER are both needed")
    known = lex.attested_elsewhere(a.root)
    if known is None:
        raise ValueError("no text in this workspace declares a counterpart table "
                         "(`config/counterpart.json`), so there is no other text "
                         "to link into")
    if other not in known:
        near = sorted(k for k in known if k.casefold() == other.casefold())
        out(a, {"form": form, "other": other, "wrote": False,
                "means": "refused: the other text prints no such form"
                         + (f" (did you mean {', '.join(near)}?)" if near else "")})
        return 1
    p = lex.path_for(form, a.root)
    existed = p.exists()
    text = (p.read_text(encoding="utf-8") if existed
            else LEX_TEMPLATE.format(form=form, extra=""))
    new = lex.set_field(text, "counterpart", other, where=str(p))
    # Parsed before it is written: a link that would not load fails here.
    if lex.parse(new, where=str(p))["counterpart"] != other:
        raise ValueError(f"{p}: the link did not read back as {other!r}")
    if a.commit and new != text:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(new, encoding="utf-8")
    out(a, {"form": form, "other": other, "path": str(p),
            "created": not existed,
            "wrote": bool(a.commit) and new != text,
            "means": ("unchanged" if new == text else "written" if a.commit
                      else "would write — pass --commit")})
    return 0


def run_lookup(a) -> int:
    with progress("indexing the corpus") as tick:
        r = search(list(a.queries), a.root, min_pages=a.min_pages,
                   context=a.context, tick=tick)
    if a.for_ref:
        from ..lookup import record_lookup
        from ..refs import norm_ref
        record_lookup(norm_ref(a.for_ref), a.root, list(a.queries), r)
    out(a, [{k: v for k, v in r.items() if k not in ("matches", "context")}],
        name="scope")
    out(a, r["matches"], name="matches", heading=True)
    out(a, r["context"], name="context", heading=True)
    return 0


def run_counterpart(a) -> int:
    from ..counterpart import match, other_index, record_shown, table
    from ..refs import norm_ref
    ref = norm_ref(a.ref)
    t = table(a.root)
    if t is None:
        raise click.UsageError(
            "this text declares no counterpart (config/counterpart.json): there is "
            "no other notation to match its forms against")
    with progress("indexing the other text"):
        oidx = other_index(a.root, t)
    rows = [match(f, a.root, t, oidx) for f in a.forms]
    record_shown(ref, a.root, rows)
    flat = [{"form": r["form"], "status": r["status"],
             **({"counterpart": m["form"], "part": m["part"], "pages": m["pages"],
                 "line": m["line"]} if (m := (r["matches"] or [None])[0]) else
                {"counterpart": "", "part": False, "pages": 0, "line": ""}),
             "gloss": "; ".join(f"{g['element']} “{g['gloss']}”" for g in r["glosses"])}
            for r in rows]
    keyed_ = _counterpart_keys(a, t)
    out(a, keyed_(flat), name="forms")
    more = [{"form": r["form"], "counterpart": m["form"], "pages": m["pages"],
             "line": m["line"]} for r in rows for m in r["matches"][1:]]
    if more:
        out(a, keyed_(more), name="also", heading=True)
    return 0


def _counterpart_keys(a, t):
    """Rows with each form's key, and its counterpart's as another book's: `chukchi:…`."""
    from ..layout import stem
    from ..names import key_of
    other = t.other_root(a.root)

    def keyed_(rows: list[dict]) -> list[dict]:
        return [{**r, "counterpart_key": f"{stem(other)}:{key_of(r['counterpart'], other)}"
                 if r["counterpart"] else ""} for r in with_key(rows, a.root)]
    return keyed_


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


def run_misses(a) -> int:
    with progress("reading the corpus") as tick:
        rep = suggest_lexicon(a.root, common=a.common, tick=tick)
    out(a, rep)
    return 0


def run_pending(a) -> int:
    from ..paths import all_refs
    from ..readings import text_refs
    from ..rulings import gloss_pending, language_pending
    # A plate has captions and no page of text.
    refs = page_refs(a) or sorted({*text_refs(a.root), *all_refs(a.root, "gt/fig")})
    pending = gloss_pending if a.glosses else language_pending
    with progress("reading the pages") as tick:
        rows = pending(a.root, refs, tick=tick)
    size = max(1, a.size)
    batches = [rows[i:i + size] for i in range(0, len(rows), size)]
    out(a, {"forms": len(rows), "occurrences": sum(r["count"] for r in rows),
            "batches": len(batches), "size": size})
    if a.batch is not None:
        if not 1 <= a.batch <= len(batches):
            raise click.UsageError(f"--batch {a.batch}: there are {len(batches)}")
        out(a, [_worklist_row(r, a.root) for r in batches[a.batch - 1]], "forms")
    return 0


def _worklist_row(r: dict, root) -> dict:
    """A form to be ruled on, named by its key wherever it is shown: the lines are quoted
    from, so they carry `{key}` where the page has the form."""
    from ..names import key_of, keyed
    row, = with_key([r], root)
    if "spellings" in row:
        row["spellings"] = [f"{f} {{{key_of(f, root)}}}" for f in row["spellings"]]
        row["note"] = keyed(row["note"], root)
    row["occurrences"] = [
        {**o, "text": keyed(o["text"], root),
         **({"spelling": key_of(o["spelling"], root)} if "spelling" in o else {})}
        for o in row["occurrences"]]
    return row


def run_propose(a) -> int:
    from pathlib import Path

    from ..rulings import audit, merge_language_batches
    paths = [Path(b) for b in a.batches]
    rep = merge_language_batches(a.root, paths, a.commit)
    out(a, rep)
    if a.audit:
        # Measurement for the coordinator; it never changes the exit code.
        for name, rows in audit(a.root, paths).items():
            if rows:
                out(a, rows, name)
    return 1 if rep["errors"] else 0


def _emit(a, fn, form: str = "") -> int:
    """The reports registered through `add`, each one call over a whole store.

    Every `fn` must take `tick`; nothing here checks it."""
    with progress("reading the corpus") as tick:
        rep = fn(a.root, tick=tick)
    if form and isinstance(rep, dict):
        rep = {k: with_key(v, a.root, form) if isinstance(v, list)
               and v and isinstance(v[0], dict) and form in v[0] else v
               for k, v in rep.items()}
    elif form:
        rep = with_key(rep, a.root, form)
    out(a, rep)
    return 0
