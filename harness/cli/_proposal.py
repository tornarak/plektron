"""`harness proposal` — the reading proposal in `review/PP-NNN/proposal.json`.

`check` is the gate and `marks` a measurement; the rest inspect or edit fields, so that
patching a proposal never needs ad-hoc Python. `set` and `replace` normalize to NFD on
write: a precomposed `ñ` typed by hand is not the file's `n` + U+0303.

These write without `--commit`: a proposal is a working file of a live pass, kept with a
`.prev` and a journal, not an authored store.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import click

from ..detectors import native_corpus
from ..marks import marks as marks_report
from ..parallel import ptrack
from ..paths import proposal_path
from ..proposal_check import DEFECT, _parse_which, line_codepoints, replace_in_field, shift_lines
from ..proposal_check import _lexicon_loader as lexicon_loader
from ..proposal_check import check as check_proposal
from ..proposal_check import fix as fix_proposal
from ..proposal_check import set_field as set_proposal_field
from ..proposal_check import set_fields as set_proposal_fields
from ..render import progress
from ._common import (
    REF_HELP,
    action,
    arg,
    group,
    one_page_only,
    opt,
    out,
    out_per_ref,
    page_refs,
    refs_arg,
    verdict,
)

PATH_HELP = "proposal file (default review/PP-NNN/proposal.json)"
FIELD_HELP = ("which field of the line to act on (default text). Applies to "
              "codepoints, set and replace alike. `class` is the note's class and "
              "takes a closed vocabulary — doubt, semantic, print, draft, layout, "
              "artifact — refused at the write rather than reported afterwards, "
              "since an unknown class reads downstream as no class at all. "
              "`native` lists the line's native forms as read off the scan, space "
              "separated — every one, including those no glyph marks, since "
              "those are the ones no rule can find")

#: A proposal line's fields. `native` is the reader's list of the line's native
#: forms: a rule finds the ones that carry notation, and only a reader finds an
#: unmarked one (`терк-арм`, 1-022), so the list is the reader's to write.
FIELDS = ("text", "resolved", "note", "class", "native")


def _which(v: str) -> str:
    """Validate `--which` (all/first/last/N/N:M) at parse time, so a typo is a usage
    error before the file is opened."""
    try:
        _parse_which(v, 1)
    except (ValueError, KeyError) as e:
        raise click.BadParameter(
            f"{v!r}: expected all, first, last, an occurrence number (3), or an "
            f"inclusive range (2:4), all 1-based — {e}") from e
    return v


def _target(p, all_: str | None = None):
    """The ref positional and `--path`, which is the pair that needs the guard.

    `--path` names *one* file, so it and a second ref are a usage error. An action that
    writes one line takes a single ref, since a line index belongs to one proposal;
    `codepoints` takes several and splits a trailing bare number off itself.
    """
    if all_:
        refs_arg(p, all_=all_)
    else:
        arg(p, "ref", metavar="PP-NNN")
        p.help = f"{p.help}\n\nPP-NNN: {REF_HELP}."
    opt(p, "--path", type=click.Path(path_type=Path), default=None, help=PATH_HELP)
    return p


def register(cli):
    g = group(cli, "proposal", "a page's reading proposal — the "
              "resolved/text cross-check, and the field editors that "
              "keep patching one out of ad-hoc Python",
              sections=("Checking", "Editing one field"), section="The passes")

    c = _target(action(g, "check", run_check, section="Checking",
                       help="cross-check the `resolved` field against the "
                       "codepoints `text` actually contains — catches a mistyped "
                       "combining mark (ring below for dot below, diaeresis for "
                       "caron) before it reaches review. Also flags a straight "
                       "apostrophe anywhere (never a genuine reading, corpus-wide) "
                       "and a bare suffix matching a known dot-prone shape "
                       "(keying_spec.md §5.1, e.g. -gɪn/-gɪt/-gɪ missing g's "
                       "dot-below). Every issue carries a severity; exit 1 on a "
                       "defect, never on an advisory alone"),
                all_="every review/ page with a proposal")
    opt(c, "--strict", is_flag=True,
        help="gate on advisories too — for a sweep meant to chase every prompt, "
             "not for a page pass, where a rare form that is simply rare would "
             "make the gate unpassable [off]")

    _target(action(g, "fix", run_fix, section="Editing one field",
                   help="apply the one unambiguous correction — a single "
                   "mark the resolved field names but the text doesn't contain, "
                   "swapped for the single mark text has that resolved doesn't — "
                   "and write the file back"),
            all_="every review/ page with a proposal")

    # `LINE` is the trailing bare number, beside the plural refs: a ref is `PP-NNN` and a
    # bare number is never one, so the two cannot be confused.
    p = _target(action(g, "codepoints", run_codepoints, section="Editing one field",
                       help="name every non-ASCII character in a "
                       "line's field, instead of running the resolved/text check — "
                       "a spot check while authoring, before resolved is even "
                       "written"
                       "\n\nLINE: the line's index, as a trailing bare number. "
                       "Omit it for every line on the page."),
                all_="every review/ page with a proposal")
    opt(p, "--field", default="text",
        type=click.Choice(FIELDS), help=FIELD_HELP)

    p = _target(action(g, "set", run_set, section="Editing one field",
                       help="set one line's field, or many lines' in one write. "
                       "The value is NFD-"
                       "normalized on write, so it never fights an Edit-tool "
                       "exact-match failure against the file's own NFD form"
                       "\n\nLINE: the line's index. Omit it and pipe a "
                       '{\"line\": \"text\"} object on stdin to set many lines at '
                       "once — a page whose every line needs authoring cannot "
                       "afford two turns per line."))
    arg(p, "line", metavar="[LINE]", required=False, default=None)
    opt(p, "--field", default="text",
        type=click.Choice(FIELDS), help=FIELD_HELP)
    opt(p, "--value", default=None, help="the replacement text; omit to read stdin")
    opt(p, "--values", default=None,
        help='the bulk form: a {"line": "text"} object setting many lines in one '
             "write, used instead of LINE. Omit both and the object is read from "
             "stdin instead")

    p = _target(action(g, "replace", run_replace, section="Editing one field",
                       help="replace occurrence(s) of --old with --new in "
                       "one line's field — the surgical alternative to `set` for a "
                       "single wrong character in an otherwise-correct line, which "
                       "retypes the whole field and risks a second, unrelated slip "
                       "while fixing the first"
                       "\n\nLINE: the line's index."))
    arg(p, "line", metavar="LINE")
    opt(p, "--old", required=True, help="text to find")
    opt(p, "--new", required=True, help="text to substitute")
    opt(p, "--field", default="text",
        type=click.Choice(FIELDS), help=FIELD_HELP)
    opt(p, "--which", default="all", callback=lambda c, prm, v: _which(v),
        help="which occurrence(s) of --old to replace — \"all\" "
             "(default), \"first\", \"last\", an occurrence number "
             "(\"3\"), or an inclusive range (\"2:4\"), all 1-based, "
             "left to right")

    p = _target(action(g, "shift", run_shift, section="Editing one field",
                       help="move a run of lines' entries one box, every field "
                       "with its text, when the text layer set that block a whole "
                       "line off its print: one box of the run lies on blank paper "
                       "and one printed line had none until it was drawn in `ocr "
                       "edit`. The decision, if there is one, moves the same way"
                       "\n\nFIRST, LAST: the run's first and last line index."))
    arg(p, "first", metavar="FIRST", type=int)
    arg(p, "last", metavar="LAST", type=int)
    opt(p, "--into", required=True, type=int,
        help="the drawn box's index, which takes the text that leaves the run")
    opt(p, "--move", required=True, type=click.Choice(["down", "up"]),
        help="which way each text moves: down for a run set a line high (its "
             "first box empty, its last line unboxed), up for one set a line low")

    p = action(g, "marks", run_marks, section="Checking",
               help="is the character distribution of these readings "
            "plausible — before a human opens them. Three arms: `rare` lists a "
            "form the corpus almost never sets (a bare g is 2.8% of Tier-1 g); "
            "`conflict` finds one word spelled two ways across the refs and the "
            "store; `ratio` compares the expected-form share, in types, against a "
            "leave-one-out prior. Pass every ref of a pass together: most pages "
            "carry a handful of Tier-1 terms, so pooling gives a sample worth "
            "holding against the corpus, and one job adrift reads differently "
            "from every job leaning the same way — the second is the prompt or "
            "the spec. Always exits 0")
    refs_arg(p, all_="every review/ page with a proposal",
             extra=": they are reported individually and pooled as scope=ALL. "
                   "**--all says less than a batch does** — the prior is "
                   "leave-one-out over gt/ocr/, so pooling every proposal drives "
                   "the sample towards its own prior and the ratio arm goes quiet")
    opt(p, "--decisions", is_flag=True,
        help="read decision.json instead of proposal.json — the last "
             "state before restore writes; the pair of runs brackets "
             "the adjudication")
    opt(p, "--min-types", type=int, default=None, metavar="N",
        help="types a scope needs before ratio judges it; under this "
             "the row reads outside=? [config/marks.json]")
    opt(p, "--rare-max", type=float, default=None, metavar="PCT",
        help="a confusable at or below this share of its axis is rare "
             "enough to list every occurrence [config/marks.json]")


def _path(a, ref: str | None = None) -> Path:
    return a.path or proposal_path(ref or a.ref, a.root)


def _proposals(a) -> list[str]:
    """The proposals this invocation names, or every one on disk.

    An empty answer is true: nothing has been proposed.

    **`captions` is a target here and is not a ref** (the caption pass holds one proposal
    for the whole corpus, `captions.py`), so it is taken out before `page_refs` normalizes.
    Only this group knows the word; `norm_ref` refuses it everywhere else. It is **not** in
    the `--all` sweep, whose report is about pages.
    """
    from ..paths import CAPTIONS

    named = getattr(a, "ref", None)
    named = [named] if isinstance(named, str) else list(named or [])
    caption_target = [r for r in named if r == CAPTIONS]
    if caption_target:
        a.ref = tuple(r for r in named if r != CAPTIONS)

    refs = page_refs(a) if (a.ref or not caption_target) else []
    one_page_only(a, {"path": "--path"}, caption_target + refs)
    if caption_target or refs:
        return caption_target + refs
    from ..paths import page_refs_under
    return [r for r in page_refs_under(a.root)
            if proposal_path(r, a.root).exists()]


def run_check(a) -> int:
    # Every ref in the run is excluded from every page's prior: two pages of one batch
    # agreeing are one witness, not two, though after `restore` both sit in `gt/ocr/`.
    # See `proposal_check._named_key_issues`.
    refs = list(_proposals(a))
    cohort = frozenset(refs)
    # Built once for the run, and lazily.
    lex = lexicon_loader(a.root, cohort)
    # `marks.page_issues`' prior: one walk of `gt/ocr/` for the run, not one per page.
    if len(refs) > 1:
        with progress("reading the corpus") as tick:
            corpus = native_corpus(a.root, tick)
    else:
        corpus = None
    # The second index: full, for the handle-resolves check. See `check`.
    lex_all = lexicon_loader(a.root, ())
    with progress("checking proposals") as tick:
        pairs = [(r, check_proposal(_path(a, r), r, a.root, cohort, lex, corpus,
                                    lex_all)) for r in ptrack(refs, tick)]
    # Exit is the worst across refs: one dirty page fails the batch.
    out_per_ref(a, pairs)
    # **Gated on defects, never on an advisory**, which is measurement (VERBS.md,
    # Conventions): a rare but correct form cannot be made common, so the gate would be
    # unsatisfiable. `--strict` is for a sweep that means to chase every prompt.
    gating = [m for _, ms in pairs for m in ms
              if a.strict or m.get("severity", DEFECT) == DEFECT]
    # Exit 0 with advisories and exit 0 with nothing found are different results, so the
    # verdict says which, for a reader that cannot run `echo $?`.
    found = [m for _, ms in pairs for m in ms]
    advisories = len(found) - len([m for m in found
                                   if m.get("severity", DEFECT) == DEFECT])
    if gating:
        means = (f"{len(gating)} gating issue{'' if len(gating) == 1 else 's'} "
                 "above — each is yours to fix, then run this again")
    elif advisories:
        means = (f"no defects; {advisories} "
                 f"advisor{'y' if advisories == 1 else 'ies'} above. An advisory "
                 "is measurement, not a fault — answer it in the line's note and "
                 "go on")
    else:
        means = "clean — no defects, no advisories"
    return verdict(a, 1 if gating else 0, means)


def run_fix(a) -> int:
    with progress("fixing") as tick:
        rows = [(r, fix_proposal(_path(a, r), a.root))
                for r in ptrack(_proposals(a), tick)]
    out_per_ref(a, rows)
    return 0


def run_codepoints(a) -> int:
    # A trailing bare integer is the line index, and the rest are refs.
    refs = list(getattr(a, "ref", None) or ())
    a.line = refs.pop() if refs and refs[-1].isdigit() else None
    a.ref = tuple(refs)
    with progress("reading codepoints") as tick:
        rows = [(r, line_codepoints(_path(a, r), a.line, a.field))
                for r in ptrack(_proposals(a), tick)]
    out_per_ref(a, rows)
    return 0


def run_set(a) -> int:
    if a.line is not None:
        value = a.value if a.value is not None else sys.stdin.read().rstrip("\n")
        out(a, set_proposal_field(_path(a), a.line, a.field, value, a.root))
        return 0
    # No LINE: a `{line: value}` object, written in a single pass (`set_fields`).
    if a.value is not None:
        raise ValueError("--value sets one line, so it needs a LINE; the bulk "
                         "form takes its object in --values or on stdin")
    # `--values` is not redundant with stdin: a page reader's guard refuses any unquoted
    # operator, so it has neither `<` nor `|`.
    raw = a.values if a.values is not None else sys.stdin.read()
    raw = raw.strip()
    if not raw:
        raise ValueError("no LINE and no values: give a line index to set one "
                         'field, or a {"line": "text"} object in --values to set many')
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"stdin is not JSON ({e}) — the bulk form takes a "
                         '{"line": "text"} object, one entry per line to set') from e
    if not isinstance(values, dict) or not values:
        raise ValueError('stdin must be a non-empty {"line": "text"} object, not '
                         f"{type(values).__name__}")
    bad = sorted(k for k, v in values.items()
                 if not str(k).isdigit() or not isinstance(v, str))
    if bad:
        raise ValueError(f"{', '.join(bad[:5])}: every key is a line index and "
                         "every value is the field's text")
    out(a, set_proposal_fields(_path(a), values, a.field, a.root))
    return 0


def run_shift(a) -> int:
    from ..lines import alto_for_lines, page_lines
    from ..recognize import MZDIR
    alto = alto_for_lines(a.ref, a.root, MZDIR)
    # The page's lines, drawn ones included: a target the page does not hold is
    # refused before anything moves, since restore would drop its text in silence.
    known = ({str(r["index"]) for r in page_lines(alto, a.root, ref=a.ref)}
             if alto.exists() else None)
    path = _path(a)
    out(a, shift_lines(path, a.first, a.last, a.into,
                       1 if a.move == "down" else -1, known,
                       path.with_name("decision.json")))
    return 0


def run_replace(a) -> int:
    out(a, replace_in_field(_path(a), a.line, a.field, a.old, a.new, a.which,
                            a.root))
    return 0


def run_marks(a) -> int:
    with progress("reading the corpus") as tick:
        rep = marks_report(_proposals(a), a.root, decisions=a.decisions,
                           min_types=a.min_types, rare_max=a.rare_max, tick=tick)
    out(a, rep)
    return 0
