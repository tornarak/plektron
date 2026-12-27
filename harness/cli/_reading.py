"""`harness reading` — the step that turns a page's scan into its lines of text.

In the order the work goes: a batch is dealt out (`queue`, `claim`), a reader looks at its
page and looks words up, writes and checks its proposal, the line boxes are repaired where
ink was missed, and the reading is accepted. The ALTO stores themselves, and the machine
reading that comes before this, are `harness ocr`'s.

**A proposal is written without `--commit`**: it is a working file of a live pass, kept
with a `.prev` and a journal. What touches `gt/` takes the flag.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import click

from ..calls import call_summary, log_call, read_calls
from ..context import build_context
from ..detectors import (
    digraph_frequency,
    mark_base_frequency,
    native_corpus,
    suffix_frequency,
    suggest_native_forms,
)
from ..dispatch import sync_all
from ..judgements import FIELDS as JUDGEMENTS
from ..judgements import PAIRS
from ..layout import repo_root, stem_for
from ..lines import (
    LINE_SHEET_H,
    NUMBER_FONT,
    NUMBER_GUTTER,
    ZOOM,
    ZOOM_CLIENT_W,
    ZOOM_MAX,
    ZOOM_OVERLAP,
    ZOOM_SHEET_H,
    ZOOM_STEPS,
    alto_for_lines,
    line_gaps,
    page_lines,
    parse_selection,
    parse_spans,
    write_line_sheets,
    write_line_zoom,
    write_numbered_page,
    zoom_window,
)
from ..lookup import index, search
from ..marks import gt_conflicts
from ..marks import marks as marks_report
from ..parallel import ptrack
from ..paths import (
    all_refs,
    clean,
    decisions_path,
    html_path,
    numbered_path,
    proposal_path,
    sheets_dir,
    zoom_dir,
)
from ..proposal_check import DEFECT, _parse_which, line_codepoints, replace_in_field, shift_lines
from ..proposal_check import _lexicon_loader as lexicon_loader
from ..proposal_check import check as check_proposal
from ..proposal_check import fix as fix_proposal
from ..proposal_check import set_field as set_proposal_field
from ..proposal_check import set_fields as set_proposal_fields
from ..refs import norm_ref
from ..render import progress
from ..review import (
    DEFAULT_BOX_LINES,
    DEFAULT_FONT,
    DEFAULT_FONT_SIZE,
    corrections,
    doubt_items,
    group_spans,
    page_context,
    page_spans,
    parse_issues,
    restore,
    summary,
)
from ._common import (
    REF_HELP,
    action,
    add_jobs,
    arg,
    exclusive,
    group,
    one_page_only,
    opt,
    out,
    out_per_ref,
    page_refs,
    refs_arg,
    verdict,
    with_key,
)
from ._ocr import OUT_HELP, _page_link, _store, _store_dir, _store_refs

CANON_REF = re.compile(r"^\d+-\d{3}$")

PATH_HELP = "proposal file (default review/PP-NNN/proposal.json)"
FIELD_HELP = ("which field of the line to act on (default text). Applies to "
              "codepoints, set and replace alike. `class` is the note's class and "
              "takes a closed vocabulary — doubt, semantic, print, draft, layout, "
              "artifact — refused at the write rather than reported afterwards, "
              "since an unknown class reads downstream as no class at all. "
              "`native` lists the line's native forms as read off the scan, space "
              "separated — every one, including those no glyph marks, since "
              "those are the ones no rule can find. The rest are judgements beside the "
              "line (`harness/judgements.py`): `misprint` (`teh => the`), `as_printed` "
              "(`form => how it is known`), `language`, `meaning` and `breakdown` "
              "(`form => what the page says`), several pairs with ` | ` between; `swapped` "
              "the next line's index; `broken` the whole word")

#: A proposal line's fields. `native` is the reader's list of the line's native
#: forms: a rule finds the ones that carry notation, and only a reader finds an
#: unmarked one (`терк-арм`, 1-022), so the list is the reader's to write.
FIELDS = ("text", "resolved", "note", "class", "native", *JUDGEMENTS)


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


#: What `counts` can count, each over the native words of the pages read.
COUNTS = {"native": suggest_native_forms, "marks": mark_base_frequency,
          "suffixes": suffix_frequency, "digraphs": digraph_frequency}


def ref_and_spec(a) -> tuple[list[str], str | None]:
    """Split `PP-NNN 11@70 13@40` into one ref and its line selection.

    One ref only, since the same line numbers name unrelated lines on another page.
    Tokens are joined with commas, so `11@70 13@40` and `11@70,13@40` are one request.

    A trailing token spelled like a canonical ref is refused: read as a line range,
    `reading zoom 1-045 1-046` would silently render lines 1 through 46 of the first page.
    `11-14` passes; a real ref has a three-digit tail.
    """
    given = list(getattr(a, "ref", None) or [])
    if len(given) > 1:
        for tok in given[1:]:
            if CANON_REF.match(tok):
                raise ValueError(
                    f"{tok!r}: one ref at a time here, then the lines on it — "
                    "a line selection follows the page it belongs to, since the "
                    "same indices name different lines on another page")
    a.ref = given[:1]
    spec = ",".join(given[1:]) or None
    return page_refs(a), spec


def register(cli):
    g = group(cli, "reading", "turning a page's scan into its lines of text: deal the "
              "pages out, look, look up, write, check, repair the line boxes, accept",
              sections=("Handing out", "Looking", "Looking up", "Writing", "Checking",
                        "Repairing lines", "Accepting"), section="The passes")

    def adder(section):
        return lambda name, **kw: action(
            g, name, globals()[f"run_{name}"], section=section, **kw)

    # Handing out
    add = adder("Handing out")

    p = add("queue", help="validate a batch of pages and write it to the "
              "claim queue, then print the ONE prompt every reader of the batch "
              "gets. The prompt names no page — each reader takes its own ref with "
              "`reading claim`, so the prompts are identical and the readers can share "
              "a cached context. Refuses a page that is not a restoration candidate "
              "— no zones, no prediction, or ground truth already present, which "
              "would collapse the two witnesses into one")
    arg(p, "ref", nargs=-1, required=False, metavar="PP-NNN")
    p.help = f"{p.help}\n\nPP-NNN: {REF_HELP}. Several may be given."
    opt(p, "--note", default=None,
                   help="a sentence appended to the branch paragraph of every page "
                        "block in this batch, e.g. \"19 lines over 5 zones suggests "
                        "a sparse page, so the gap check matters more than usual "
                        "here\". Per-page notes want separate queue calls")
    opt(p, "--order", is_flag=True,
        help="queue nothing: list the unread pages in the order that front-loads the "
             "lexicon, each step the page whose native forms not yet seen recur most on "
             "the other unread pages. Worked out on every call, so the next batch is the "
             "next rows after each acceptance. With no refs, every unread page")
    opt(p, "--limit", type=int, default=None, help="with --order, only the first N pages [all]")

    add("claim", help="take the next unclaimed ref off the queue and print that "
        "page's block — the ref, and what the four-store survey found. Takes no "
        "ref: that is the point, the page arriving from a tool call rather than "
        "from a prompt that would then differ between siblings. Exit 1 when the "
        "queue is empty")

    p = refs_arg(add("reconcile", help="what the batch came back with — each named "
              "ref keyed, claimed with no proposal, or never claimed at all. Exit "
              "1 naming any that produced nothing: a page dealt twice or not at "
              "all is a valid ref and fails silently everywhere else"))

    p = add("sync",
               help="refill the groundtruth-reader's transcluded blocks from "
               "the files they name. The reader's whole contract has to sit in "
               "its system prompt and `keying_spec.md` has to stay one file, so "
               "the spec is copied in and `test_transclusion.py` fails on a "
               "copy that disagrees with its source. **Edit the source, then "
               "run this** — `reading queue` does it too, but on the way out of a "
               "dispatch, which is no help to a spec edit made between batches. "
               "Bare form names the stale blocks and writes nothing")
    opt(p, "--commit", is_flag=True,
        help="actually rewrite the agent file — bare form only reports which "
             "sources its blocks have drifted from")

    # Looking
    add = adder("Looking")
    p = add("context",
               help="the whole per-page contract, on stdout — seam state, ToC "
               "neighbourhood, figure zones and their captions, OCR line ids, "
               "detector flags: everything about the page not in its tei/ file, "
               "and what `tei validate` checks the page against. Deterministic "
               f"and precomputed"
               f"\n\nPP-NNN: {REF_HELP}.")
    # Singular: the payload is one page's whole contract.
    arg(p, "ref", metavar="PP-NNN")


    p = _store(refs_arg(add("numbered", help="the whole page with each line's index "
              "drawn in a left gutter, into review/PP-NNN/numbered.png — the "
              "reading pass's first image, and its only one on a page that raises "
              "no doubt. A third of what the page's contact sheets cost to read")))
    opt(p, "--gutter", type=int, default=NUMBER_GUTTER,
                   help=f"px added left of the page for the labels (default "
                        f"{NUMBER_GUTTER}) — added, not overlaid, so a label never "
                        "covers the marginal material a crop's padding recovers")
    opt(p, "--font", "font_size", type=int, default=NUMBER_FONT,
                   help=f"label px in the written image (default {NUMBER_FONT}); a "
                        "full page is delivered at roughly 0.64x whatever is sent, "
                        "so this is about 1.5x the size you want to read")
    opt(p, "--out", type=click.Path(path_type=Path), default=None,
                   help="output file (default review/PP-NNN/numbered.png)")
    opt(p, "--zones", type=click.Choice(("gt", "mz")), default=None,
        help="also bracket each zone of this store in a right-hand gutter, "
             "labelled with its number and its type's editor key, as `zones "
             "bands` numbers them. --store still names the line store")

    # A contact sheet shows whole lines, so `run_sheets` refuses `@LO-HI` rather than
    # ignoring it.
    p = _store(refs_arg(add("sheets", help="compose the line crops into labelled "
              "contact sheets in review/PP-NNN/sheets/, index drawn in the "
              "margin, nothing downscaled — the reading pass's instrument; emits "
              "the sheet/lines map instead of the line table"),
              extra=", followed by the line indices to sheet — "
                    "`reading sheets 1-048 7,20,22-26` or `reading sheets 1-048 7 20 22-26`, "
                    "and the whole page if you name none. The rung above "
                    "`numbered`: sheet the lines that image left in doubt, with "
                    "their neighbours"))
    opt(p, "--per-sheet", type=int, default=40,
                   help="lines per contact sheet, upper bound only — --height "
                        "packs by height first (default 40)")
    opt(p, "--height", "sheet_h", type=int, default=LINE_SHEET_H,
                   help=f"max contact-sheet height in px (default {LINE_SHEET_H}); "
                        "fewer, fuller sheets for the same lines")
    opt(p, "--out", type=click.Path(path_type=Path), default=None, help=OUT_HELP)

    p = _store(refs_arg(add("zoom", help="magnify selected places — overlapping strips "
              "at an integer scale, packed into as few sheets as the height "
              "budget allows, for the second look a contact sheet leaves open"),
              extra=", followed by the places to magnify: `reading zoom 1-048 11@70 "
                    "13@40 23@60` is three crops, one call, one sheet. `N@P` "
                    "centres a crop at a percentage of that line's width, `N@LO-HI` "
                    "takes a range, and a bare `N` takes the whole line. The edges "
                    "are pinned, so `@0` is the head of the line and `@100` its "
                    "tail whatever its length — `@100` is where a footnote "
                    "reference sits, `@0` where its opener sits, and neither asks "
                    "you to estimate. One line may be named at several places "
                    "(`1@0 1@100`) and renders one crop each"))
    opt(p, "--zoom", type=click.Choice(ZOOM_STEPS), default=ZOOM,
                   help=f"display px per source px, as delivered — {ZOOM} or "
                        f"{ZOOM_MAX}, nothing between (default {ZOOM}). 2 is the "
                        "second look at a line a contact sheet left open; 4 is "
                        "for one mark on one word and warns when used, because "
                        "at 300 dpi a character is ~30 px and every ink pixel is "
                        "already a 4x4 block — past it a magnifier returns the "
                        "resampler, not the page. 3 was legal and became the "
                        "default hesitation; 1 is what a contact sheet already is")
    opt(p, "--reason", required=True,
                   help="why this crop, in a few words — recorded in the call and "
                        "so visible to `agents transcripts`. Required because a "
                        "zoom nobody has to justify is one nobody counts: the "
                        "pages that failed did so at 59 and 81 crops apiece, each "
                        "individually plausible. Naming the question before the "
                        "call is also what distinguishes re-aiming a miss from "
                        "asking the same thing louder")
    opt(p, "--window", type=int, default=None,
                   help="source px per strip; derived from --zoom so that the "
                        "delivered scale really is --zoom. Overriding it upward "
                        "makes the sheet exceed the client width, and the scale "
                        "is then whatever the client's fitting leaves")
    opt(p, "--client-w", type=int, default=ZOOM_CLIENT_W,
                   help=f"px the reading client shows per image (default "
                        f"{ZOOM_CLIENT_W}); every sheet is padded to exactly "
                        "this, so the scale does not vary with how long the "
                        "lines are")
    opt(p, "--overlap", type=int, default=ZOOM_OVERLAP,
                   help=f"px shared by consecutive strips (default "
                        f"{ZOOM_OVERLAP}), so no glyph is only ever seen cut")
    opt(p, "--height", "sheet_h", type=int, default=ZOOM_SHEET_H,
                   help=f"max sheet height in px (default {ZOOM_SHEET_H}) — a "
                        "taller sheet gets fitted to the display, undoing the zoom")
    opt(p, "--smooth", is_flag=True,
                   help="Lanczos instead of nearest-neighbour: better for "
                        "comparing letterforms, worse for deciding whether a "
                        "faint mark is present, since it invents greys")
    opt(p, "--out", type=click.Path(path_type=Path), default=None,
                   help="output directory (default review/PP-NNN/zoom)")
    opt(p, "--key", "key_sets", default=None, metavar="ID[,ID]",
                   help="which sets of the text's glyph key hang under each sheet, "
                        "by id (`reading key` lists them): the face's own print of the "
                        "letters a reader confuses, cut from ratified lines, at the "
                        "sheet's scale. Default: the key's own `default` sets at 2x "
                        "(one row), none at 4x, where a set is a row to itself — "
                        "name the set the question is about. A text without a key "
                        "gets none")

    p = add("key", help="render the text's glyph key, config/glyph_key.json — the "
            "editor-ruled crops `reading zoom` hangs under its sheets, drafts included "
            "and marked, for the editor to approve — or, with --ruler, one ratified "
            "line with ticks in ALTO coordinates to read a cell's x range off")
    opt(p, "--zoom", type=click.Choice(ZOOM_STEPS), default=ZOOM,
                   help=f"display px per source px, as `reading zoom` delivers (default {ZOOM})")
    opt(p, "--set", "sets", multiple=True,
                   help="only this set, by id; repeatable [every set]")
    opt(p, "--ruler", nargs=2, default=None, metavar="REF N",
                   help="instead of the key, gt line N of REF with ticks every 10 "
                        "ALTO units, numbered every 50")
    opt(p, "--out", type=click.Path(path_type=Path), default=None,
                   help="output file (default review/_key/key{zoom}.png, or "
                        "review/_key/ruler-REF-lN.png)")

    refs_arg(add("calls", help="every image this page's reading has opened, in "
             "order, with each zoom's stated reason — written by the tools, not "
             "recalled at the end. Paste it into your report rather than "
             "summarizing it: a tally reconstructed once the answer is known "
             "comes out flattering, and every report in the batch that prompted "
             "this understated its own by two to five times"),
             all_="every page that has a ledger — what the pass has spent, "
                  "page by page, which is the only view that shows one reader "
                  "as an outlier rather than as a number")

    # Looking up
    add = adder("Looking up")
    p = add("lookup",
               help="a ratified native form by a typeable key, with the lines it "
               "was printed on. **The key is marked ASCII and deliberately not "
               "pretty** — `Kuluˊči` is `Kulu'c^i` — because a plain-ASCII key "
               "would spell `Kavraˊlɪt` as `kavralit` and teach an `i` that is not "
               "there, which is the corpus's largest correction family. Match is a "
               "substring of the key, the fold, the form or the key's bare "
               "reduction, so `kulu` finds it. **A word the book spells more than "
               "one way yields no key at all**, and a ruling in "
               "rulings/as_printed does not restore it: that ruling says the "
               "ambiguity is real. The key is what a reader writes in braces for "
               "`reading set` to expand. Reports; never gates"
               "\n\nQUERY: any substring; several are an OR, and a page's whole "
               "unglossed vocabulary belongs in one call — `reading lookup kelet "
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

    p = add("counts",
            help="how often the pages read so far set something, before the raster is "
            "opened: `native` the commonest native words, `marks` each base letter bare "
            "against marked (is a bare g or a dotted g̣ the likelier reading), "
            "`suffixes` word endings of 2-8 letters, `digraphs` letter pairs and triples "
            "with the commonest endings stripped. Reports; never gates"
            "\n\nKIND: which of the four; several are several tables")
    arg(p, "kinds", nargs=-1, required=True, type=click.Choice(tuple(COUNTS)),
        metavar="KIND...")

    # Writing
    add = adder("Writing")
    p = _target(add("set",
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
    opt(p, "--old", default=None,
        help="change this text to --new inside the field and leave the rest alone, "
             "for one wrong character in a line otherwise right: retyping the whole "
             "line risks a second slip while fixing the first")
    opt(p, "--new", default=None, help="what --old becomes")
    opt(p, "--which", default="all", callback=lambda c, prm, v: _which(v),
        help="which --old to change: \"all\", \"first\", \"last\", a number "
             "(\"3\") or a range (\"2:4\"), counted from 1 [all]")
    opt(p, "--fix", is_flag=True,
        help="apply the one unambiguous correction on each line: a single mark `resolved` "
             "names and `text` lacks, for the single mark `text` has that `resolved` "
             "does not name")

    p = _target(add("shift",
                       help="move a run of lines' entries one box, every field "
                       "with its text, when the text layer set that block a whole "
                       "line off its print: one box of the run lies on blank paper "
                       "and one printed line had none until it was added with "
                       "`reading add`. The decision, if there is one, moves the same way"
                       "\n\nFIRST, LAST: the run's first and last line index."))
    arg(p, "first", metavar="FIRST", type=int)
    arg(p, "last", metavar="LAST", type=int)
    opt(p, "--into", required=True, type=int,
        help="the drawn box's index, which takes the text that leaves the run")
    opt(p, "--move", required=True, type=click.Choice(["down", "up"]),
        help="which way each text moves: down for a run set a line high (its "
             "first box empty, its last line unboxed), up for one set a line low")

    # `LINE` is the trailing bare number, beside the plural refs: a ref is `PP-NNN` and a
    # bare number is never one, so the two cannot be confused.
    p = _target(add("codepoints",
                       help="name every non-ASCII character in a "
                       "line's field, instead of running the resolved/text check — "
                       "a spot check while authoring, before resolved is even "
                       "written"
                       "\n\nLINE: the line's index, as a trailing bare number. "
                       "Omit it for every line on the page."),
                all_="every review/ page with a proposal")
    opt(p, "--field", default="text",
        type=click.Choice(FIELDS), help=FIELD_HELP)

    # Checking
    add = adder("Checking")
    c = _target(add("check", constraints=(exclusive("pool", "text"),),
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
    opt(c, "--pool", is_flag=True,
        help="the batch's question instead: is the spread of characters over all the "
             "pages named plausible. `rare` lists a form the corpus almost never sets, "
             "`conflict` one word spelled two ways, `ratio` the share of expected forms "
             "against the corpus without these pages. Name every page of the batch: one "
             "adrift is that reader, all leaning one way is the prompt. Exit 0")
    opt(c, "--decisions", is_flag=True,
        help="with --pool, read decision.json instead of proposal.json")
    opt(c, "--text", "text", is_flag=True,
        help="check the accepted text instead: every line-end comma the draft lacks, every decision that does not say what its "
             "gt/ocr/ line says, which the next restore would undo (exit 1), and every "
             "word the book sets two ways (listed). A pair the book itself prints both "
             "ways takes `as_printed` rows")
    opt(c, "--commit", is_flag=True,
        help="with --text, write gt/ocr/'s text into each decision that differs, "
             "keeping what it read in its note")

    p = _store(add("witness", help="this page's lines beside another reading of them. "
              "With --witness, the master's lines beside that printed copy's, aligned by "
              "text and marked same / spacing / differ / alone, with the native forms "
              "either reads. Without it, the proposal beside the machine's reading, by "
              "kind of difference"))
    refs_arg(p, all_="every page holding a proposal and no decision; not with --witness")
    opt(p, "--witness", "wid", metavar="ID", default=None,
        help="a printed copy's id in project.json [the machine's own reading]")
    opt(p, "--differ", is_flag=True,
        help="with --witness, only the lines the copies disagree on or that carry a "
             "native form")
    opt(p, "--spans", is_flag=True,
        help="without --witness, every difference singly, not grouped by kind")

    p = add("blind", help="the words a reader says are meant as printed (`as_printed`), for "
            "a second reader who is told nothing. Cuts each word nobody has read over out of "
            "its line, prints where each stands and, on stderr, the prompt for one "
            "blind-reader agent a page. With PLACE and --value, that agent's answer: kept "
            "beside the line as `second`, and compared here with what the first wrote"
            "\n\nPLACE: line@percent, as the prompt names it.")
    refs_arg(p, all_="every page holding a proposal and no decision")
    opt(p, "--value", default=None, help="what the picture shows at PLACE, the words either "
        "side with it")
    opt(p, "--by", default=None, metavar="model:NAME", help="who read it. Goes with --value")

    # Repairing lines
    add = adder("Repairing lines")

    p = _store(refs_arg(add("gaps", help="bands of ink on the raster that no TextLine "
              "covers — the dropped-line detector. The segmentation this corpus "
              "was built from drops whole printed lines and nothing else "
              "notices, because the text that IS there is correct. Measured off "
              "the page, so the geometry a repair needs comes with the report. "
              "Expect running heads and folios among the hits: a band is a place "
              "to look, not a verdict"),
              all_="every page the store read holds — the corpus dropped-line "
                   "sweep, at a raster read per page"))
    add_jobs(p)

    p = add("split", help="part one gt/ocr/ line the segmenter ran across a gutter: "
            "the left part keeps the line's identity, its box cut at --at and its "
            "text cut before --before; the right part becomes a line of its own "
            "straight after it. Nothing is retyped, and the cut must fall on bare "
            "paper. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "index", type=int, metavar="LINE")
    opt(p, "--at", type=int, required=True, metavar="X",
        help="the x of the cut, in the gutter, in the line's own coordinates")
    opt(p, "--before", required=True, metavar="TEXT",
        help="where the text divides: the right part starts here. Must occur "
             "once in the line, and not at its start")
    opt(p, "--commit", is_flag=True,
        help="write gt/ocr/ and the review files; report otherwise")

    p = add("move", help="set one gt/ocr/ line straight before or after another: "
            "a gt/ page is read in the order its file holds, so this is how its "
            "order is corrected. The review files' keys move with their lines. "
            "Report by default")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "index", type=int, metavar="LINE")
    opt(p, "--before", type=int, metavar="LINE",
        help="the line it goes straight before")
    opt(p, "--after", type=int, metavar="LINE",
        help="the line it goes straight after")
    opt(p, "--note", required=True, metavar="TEXT",
        help="why the page reads it there; kept on the line in decision.json")
    opt(p, "--commit", is_flag=True,
        help="write gt/ocr/ and the review files; report otherwise")

    p = add("box", help="move edges of one gt/ocr/ line's box onto its ink: each "
            "of --x0 --x1 --y0 --y1 given replaces that edge, the rest stay. "
            "Refused where the box's centre would change zone or an edge would "
            "cut a letter. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "index", type=int, metavar="LINE")
    for edge, what in (("x0", "left"), ("x1", "right"), ("y0", "top"),
                       ("y1", "bottom")):
        opt(p, f"--{edge}", type=int, metavar="PX",
            help=f"the box's {what} edge, in raster coordinates [kept]")
    opt(p, "--note", required=True, metavar="TEXT",
        help="what the box missed; kept on the line in decision.json")
    opt(p, "--commit", is_flag=True, help="write gt/ocr/; report otherwise")

    p = add("add", help="give a printed line the segmenter missed a box of its own, in "
            "gt/lines/, off the box `gaps` prints. Every store then holds the line, empty: "
            "its text is read like any other's. Refused outside every zone (the zoning is "
            "what is short) and over a line that is there. "
            "Report by default")
    arg(p, "ref", metavar="PP-NNN")
    for edge, what in (("x0", "left"), ("x1", "right"), ("y0", "top"),
                       ("y1", "bottom")):
        opt(p, f"--{edge}", type=int, required=True, metavar="PX",
            help=f"the line's {what} edge, in raster coordinates")
    opt(p, "--withdraw", is_flag=True, help="take back the added line whose box this is, if it is not keyed yet")
    opt(p, "--commit", is_flag=True, help="write gt/lines/; report otherwise")

    p = add("omit", help="say why a patch of ink has no line of its own, in "
            "gt/lines/_ink_exempt.json, so `gaps` stops asking: not type, already keyed "
            "in another line, or a column deliberately left out — the Chukchi column of a "
            "parallel text — where `tei generate` sets a gap. That last is refused while "
            "a keyed line stands in the column. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    for edge, what in (("x0", "left"), ("x1", "right"), ("y0", "top"),
                       ("y1", "bottom")):
        opt(p, f"--{edge}", type=int, required=True, metavar="PX",
            help=f"the patch's {what} edge, in raster coordinates")
    opt(p, "--kind", type=click.Choice(("column", "ink", "keyed")), required=True,
        help="`column` type left untranscribed, `ink` no type at all, `keyed` type that "
             "the line --by already holds")
    opt(p, "--by", type=int, default=None, metavar="LINE",
        help="with --kind keyed, the line that holds it")
    opt(p, "--note", required=True, metavar="TEXT",
        help="what stands there and who ruled it out")
    opt(p, "--withdraw", is_flag=True, help="remove the ruling whose box this is")
    opt(p, "--commit", is_flag=True,
        help="write gt/lines/_ink_exempt.json; report otherwise")

    # Accepting
    add = adder("Accepting")

    # Not paged: it prints a URL and blocks in `serve_forever`.
    p = _store(add("review", pageable=False,
               constraints=(exclusive("issues", "html", "doubts"),),
               help="adjudicate reading proposals in the browser, one or more "
                    "pages in one session — serves on 127.0.0.1 and accepts "
                    "saves into review/PP-NNN/decision.json"))
    refs_arg(p, all_="every page holding a proposal and no decision — the "
                     "pending-adjudication queue",
             extra=": walked in the order named, one page on screen at a time")
    opt(p, "--html", is_flag=True,
                    help="write the review page to review/PP-NNN/review.html "
                         "instead of serving it. No destination knob: the page "
                         "embeds its crops as data URIs, so where it sits is "
                         "nobody's business but the pass's, and serving is the "
                         "usual route")
    # The refs come from the list, so the positional is refused beside it.
    opt(p, "--issues", default=None, metavar="PATH",
                    help="serve one document of individually flagged lines instead "
                         "of a page at a time: `PP-NNN:LINE issue text` per line, "
                         "read from PATH or from stdin for `-`. Each field gets a "
                         "context line either side, and every one needs a ruling — "
                         "the reading is pre-filled and most will not need it "
                         "changed. It **patches** adjudicated pages: a ref with no "
                         "decision is refused, since the unlisted lines would be "
                         "written as though somebody had read them — except under "
                         "a text's `prose_stands`, where it writes a partial "
                         "decision that the page review completes. Saves whole or "
                         "not at all")
    opt(p, "--doubts", is_flag=True,
                    help="serve the --issues document built from the named pages' "
                         "`doubt` lines, one cross-page pass before the page-at-"
                         "a-time go-over. On a page with no decision yet the save "
                         "is partial, which keeps the page in the queue and off "
                         "`restore` until it has been reviewed whole")
    opt(p, "--port", type=int, default=8731, help="this editor's door onto the shared server")
    # Type, for the two rendered modes: an entry box set in the book's own face is easier
    # to compare with a crop. These set where the page *starts*; it has live steppers for
    # the size and the box, remembered per browser.
    opt(p, "--font", default=None, metavar="NAME",
        help=f"font family for the entry boxes, prepended to the standing "
             f"fallbacks so an uninstalled name still renders [{DEFAULT_FONT}]")
    opt(p, "--font-size", type=int, default=None, metavar="PX",
        help=f"entry text size [{DEFAULT_FONT_SIZE}]")
    opt(p, "--box-lines", type=int, default=None, metavar="N",
        help=f"lines an entry box holds before it grows — a floor, not a cap "
             f"[{DEFAULT_BOX_LINES}]")

    p = refs_arg(add("triage", help="the lines a human still owes a "
                 "`readings_publish` text — flagged, Tier-1, and the random "
                 "sample of the rest — as the list `reading review --issues` serves, "
                 "and what the sample ruled on so far says about the lines nobody "
                 "reads. Exits 1 on `stop`"),
                 all_="every page holding a proposal and no gt/ocr/ page")
    opt(p, "--issues", is_flag=True,
        help="print the list alone, `PP-NNN:LINE why` a line, to pipe into "
             "`reading review --issues -`")

    p = _store(refs_arg(add("restore", help="preview (default) or write adjudicated "
              "review decisions into gt/ocr/ as ground truth, keeping the source "
              "geometry — --commit required to write. Reports mode=restoration "
              "(filled from another store) or mode=revision (the finished page "
              "re-edited in place)"),
              all_="every page holding an adjudicated decision.json, skipping "
                   "those whose ground truth is already newer than it"))
    opt(p, "--force", is_flag=True,
                   help="overwrite a target that already holds text. Every page "
                        "in gt/ocr/ does now that the rebuild is complete, so "
                        "this is how a revision says it meant it — required for "
                        "one. Under --all it carries the same intent one step "
                        "further and ignores the mtime skip as well")
    opt(p, "--commit", is_flag=True,
                   help="actually write gt/ocr/ — bare form only previews the "
                        "report (edits, geometry_drift, text_mismatch)")

    p = _store(refs_arg(add("publish", help="lay a page's reading into llm/ocr/ "
              "unreviewed, for `tei generate` to build at #llm — only under the "
              "text's `readings_publish` ruling, never into gt/ocr/, and never "
              "once the checked sample says stop. Report by default"),
              all_="every page holding a proposal and no gt/ocr/ page"))
    opt(p, "--commit", is_flag=True, help="write llm/ocr/; report otherwise")

    p = add("corrections", help="what readers actually get wrong: the "
            "character-level proposal->decision corrections, aggregated across "
            "every adjudicated page. The pass's own error profile, which nothing "
            "recorded — restore computes this diff per page and discards it. "
            "An aggregate: refs scope it, they do not multiply it. Always exits 0")
    refs_arg(p, all_="every review/ page holding both files")
    opt(p, "--since", metavar="DATE", default=None,
                   help="only pages whose decision.json saved_at sorts at or "
                        "after this (e.g. 2026-07-31). The store spans this "
                        "project's own history and its oldest error classes are "
                        "ones later rules made impossible, so an unscoped run is "
                        "partly archaeology; a page with no saved_at is excluded "
                        "and named in skipped_unstamped rather than dropped")
    opt(p, "--min", type=int, default=1, metavar="N",
                   help="drop changes seen fewer than N times [1]")

    # No `--commit`: it removes only derived, regenerable output.
    p = refs_arg(add("clean", help="remove a page's derived working files (crops, "
             "sheets, zoom, review.html) — leaving proposal.json and "
             "decision.json in place; run once a page is restored"),
             all_="every review/ page")


def run_gaps(a) -> int:
    from ..corrections import load_lines
    from ..parallel import pmap
    refs = _store_refs(a)
    with progress("measuring ink") as tick:
        done = pmap(lambda r: line_gaps(r, a.root, _store_dir(a)), refs, a.jobs,
                    tick)
    out_per_ref(a, list(zip(refs, done, strict=True)))
    # A corrected band is covered by its box and drops out of the table, so the corrections
    # are listed apart: otherwise a worked page looks like one nobody has opened. Each with
    # its zone and box, since a bare count sends a reader hunting for it by zoom.
    from ..lines import _band_zone
    from ..readings import zone_source
    from ..zones import read_zones
    rows = []
    with progress("reading corrections") as tick:
        for r in ptrack(refs, tick):
            zs = read_zones(r, a.root, store=zone_source(r, a.root)[0])
            for c in load_lines(r, a.root):
                box = {"hpos": c["x0"], "vpos": c["y0"],
                       "width": c["x1"] - c["x0"], "height": c["y1"] - c["y0"]}
                rows.append({"ref": r, "zone": _band_zone(box, zs) or "-",
                             "vpos": box["vpos"], "hpos": box["hpos"],
                             "width": box["width"], "height": box["height"],
                             "keyed": c["text"] or ""})
    if rows:
        out(a, {"pages_corrected": len({x["ref"] for x in rows}),
                "corrections": len(rows), "corrected": rows}, "pages_corrected")
    # A `covered` ruling names a line index, so the store can falsify it; "not type" rests on
    # the paper alone and cannot be checked here. Reported, never gated: `gaps` is
    # measurement (VERBS.md, Conventions).
    from ..lines import covered_faults
    with progress("checking covered rulings") as tick:
        faults = [f for r in ptrack(refs, tick)
                  for f in covered_faults(r, a.root, _store_dir(a))]
    if faults:
        out(a, {"covered_faults": faults}, "covered_faults")
    return 0


def run_split(a) -> int:
    from ..corrections import split_line
    from ..refs import norm_ref
    try:
        rep = split_line(norm_ref(a.ref), a.index, a.at, a.before, a.root, a.commit)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_move(a) -> int:
    from ..line_order import move_line
    from ..refs import norm_ref
    if (a.before is None) == (a.after is None):
        raise click.UsageError("name exactly one of --before and --after")
    side, anchor = ("before", a.before) if a.before is not None else ("after", a.after)
    try:
        rep = move_line(norm_ref(a.ref), a.index, side, anchor, a.note, a.root, a.commit)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_box(a) -> int:
    from ..corrections import box_line
    from ..refs import norm_ref
    edges = {"x0": a.x0, "x1": a.x1, "y0": a.y0, "y1": a.y1}
    if all(v is None for v in edges.values()):
        raise click.UsageError("name at least one of --x0 --x1 --y0 --y1")
    try:
        rep = box_line(norm_ref(a.ref), a.index, edges, a.note, a.root, a.commit)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_claim(a) -> int:
    """One ref off the queue, rendered. Exit 1 when there is nothing left.

    Never an empty success, which would invite the reader to pick a page for itself.
    """
    from ..dispatch import claim, reading_track
    rec = claim(a.root, reading_track(a.root))
    if rec is None:
        click.echo(
            "nothing left to claim — the queue is empty or every ref on it is "
            "taken. Stop and say so; do not pick a page yourself.", err=True)
        return 1
    if getattr(a, "json", False):
        out(a, [rec])
    else:
        click.echo(rec["page_block"])
    return 0


def run_reconcile(a) -> int:
    from ..dispatch import reading_track, reconcile
    rows = reconcile(page_refs(a), a.root, reading_track(a.root))
    out(a, rows, name="refs")
    missing = [r for r in rows if r["state"] != "keyed"]
    if not missing:
        return 0
    held = [r["ref"] for r in missing if r["state"].startswith("CLAIMED")]
    click.echo(
        f"{len(missing)} of {len(rows)} produced no proposal: "
        f"{', '.join(r['ref'] for r in missing)}. "
        + (f"{len(held)} still held by a reader that took the page and did not "
           f"come back ({', '.join(held)}) — check it is not simply still "
           "running, then decide whether to re-queue."
           if held else
           "None of them was claimed, so no reader ever took them: the queue "
           "outran the readers, or they were never sent."), err=True)
    return 1


def _zone_brackets(ref: str, root: Path, store: str) -> list[dict]:
    """The store's zones numbered as `zones bands` numbers them, each with its key."""
    from ..zones import MZDIR, ZONEDIR, read_zones
    from ..zones_config import load_config, types_by_label
    keys = {k: t.get("key", "?") for k, t in types_by_label(load_config(root)).items()}
    zs = read_zones(ref, root, store=MZDIR if store == "mz" else ZONEDIR)
    return [{"band": i, "key": keys.get(z["label"], "?"), "y0": z["y0"], "y1": z["y1"]}
            for i, z in enumerate(zs, 1)]


def run_numbered(a) -> int:
    refs = page_refs(a)
    one_page_only(a, {"out": "--out"}, refs)
    rows = []
    with progress("numbering") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            drawn: list = []
            rows.append(write_numbered_page(
                r, a.out or numbered_path(r, a.root), a.root, _store_dir(a),
                gutter=a.gutter, font_size=a.font_size,
                zones=_zone_brackets(r, a.root, a.zones) if a.zones else None,
                zone_store=a.zones or "", drawn=drawn))
            log_call(r, "numbered", a.root, images=1, store=_store_dir(a),
                     zones=a.zones, gutter=a.gutter, font_size=a.font_size, boxes=drawn)
    out(a, rows)
    return 0


def run_sheets(a) -> int:
    refs, spec = ref_and_spec(a)
    one_page_only(a, {"out": "--out"}, refs)
    if spec and "@" in spec:
        raise click.UsageError(
            "reading sheets shows whole lines and cannot honour a @ place; "
            "drop it here, or use `reading zoom`, which can.")
    pairs = []
    with progress("building sheets") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            drawn: list = []
            pairs.append((r, write_line_sheets(
                r, a.out or sheets_dir(r, a.root), a.root, _store_dir(a),
                per_sheet=a.per_sheet, sheet_h=a.sheet_h,
                only=parse_selection(spec) if spec else None, drawn=drawn)))
            log_call(r, "sheets", a.root, only=spec or "all",
                     images=len(pairs[-1][1]), store=_store_dir(a),
                     per_sheet=a.per_sheet, sheet_h=a.sheet_h, boxes=drawn)
    out_per_ref(a, pairs)
    return 0


def apparatus_hits(recs, asked) -> list[int]:
    """Which of the asked-for line indices sit in an apparatus zone (`FOLIO_ZONES`), in
    order. A line the page does not carry is **not** a hit: that is a different error.
    """
    from ..refs import FOLIO_ZONES
    zoned = {int(r["index"]): r.get("zone")
             for r in recs if r.get("index") is not None}
    return [i for i in sorted(asked) if zoned.get(i) in FOLIO_ZONES]


def discard_hits(recs, asked) -> list[int]:
    """Which of the asked-for line indices sit in a DiscardZone, in order: lines
    the edition does not transcribe, so a zoom on one has nothing to read."""
    from ..refs import DISCARD_ZONES
    zoned = {int(r["index"]): r.get("zone")
             for r in recs if r.get("index") is not None}
    return [i for i in sorted(asked) if zoned.get(i) in DISCARD_ZONES]


def _refuse_apparatus(ref: str, spec: str | None, a) -> None:
    """Refuse a zoom aimed at the head line, the folio, a signature mark (`FOLIO_ZONES`),
    or a line in a DiscardZone.

    A folio is two or three ASCII digits in plain type, and a crop says nothing about it
    that the numbered page has not. Readers told not to zoom it kept doing so, at great
    token cost, so it is refused; the message names what to use instead.
    """
    if not spec:
        return
    from ..lines import page_lines
    try:
        recs = page_lines(alto_for_lines(ref, a.root, _store_dir(a)), a.root, ref=ref)
    except Exception:
        return          # a page whose lines will not load has a louder problem
    asked = parse_spans(spec)
    gone = discard_hits(recs, asked)
    if gone:
        raise ValueError(
            f"line{'s' if len(gone) > 1 else ''} {', '.join(map(str, sorted(gone)))} "
            f"of {ref} {'lie' if len(gone) > 1 else 'lies'} in a DiscardZone, "
            "which this edition does not "
            "transcribe: there is nothing to read there, and the line is keyed "
            "empty at restore")
    hit = apparatus_hits(recs, asked)
    if not hit:
        return
    which = ", ".join(str(i) for i in hit)
    raise ValueError(
        f"line{'s' if len(hit) > 1 else ''} {which} of {ref} "
        f"{'are' if len(hit) > 1 else 'is'} apparatus — the running title, the "
        "folio, or a signature mark — and zooming it is refused. It is plain "
        "type in a labelled zone, so `reading numbered` shows it whole and a contact "
        "sheet shows it larger; no crop of it has ever settled anything a "
        "composite did not. Read it off the rung you are already on, and if the "
        "printed number runs wider than its box, `reading gaps` says so and you key "
        "what is printed. Re-run naming only the lines you have a letterform "
        "question about.")


def run_zoom(a) -> int:
    refs, spec = ref_and_spec(a)
    one_page_only(a, {"out": "--out"}, refs)
    _refuse_apparatus(refs[0], spec, a)
    # Whether this page has ever been zoomed, asked *before* this call is logged:
    # the standing guidance below prints once per page, not once per crop.
    first = not any(c.get("action") == "zoom" for c in read_calls(refs[0], a.root))
    from .. import glyph_key
    wanted = ([s for s in a.key_sets.split(",") if s] if a.key_sets is not None
              else (None if a.zoom != ZOOM_MAX else []))
    footer = glyph_key.footer(a.root, a.zoom, a.client_w, wanted) if wanted != [] else None
    key = glyph_key.load(a.root) if wanted != [] else None
    key_sets = (key["default"] if wanted is None else wanted) if key else []
    pairs = []
    with progress("zooming") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            drawn: list = []
            pairs.append((r, write_line_zoom(
                r, a.out or zoom_dir(r, a.root),
                only=parse_spans(spec) if spec else None,
                zoom=a.zoom, window=a.window, overlap=a.overlap,
                sheet_h=a.sheet_h, client_w=a.client_w,
                store=_store_dir(a), root=a.root,
                smooth=a.smooth, footer=footer, drawn=drawn)))
            log_call(r, "zoom", a.root, reason=a.reason, zoom=a.zoom,
                     only=spec or "all", smooth=a.smooth,
                     images=len(pairs[-1][1]), store=_store_dir(a),
                     window=a.window or zoom_window(a.zoom, a.client_w),
                     overlap=a.overlap, sheet_h=a.sheet_h, client_w=a.client_w,
                     key=key_sets or None, boxes=drawn)
    out_per_ref(a, pairs)
    # The standing guidance prints once per page, on the first zoom, since it is
    # 600-2,000 tokens. What prints on every call is what is *about* that call.
    from ..layout import dpi as text_dpi
    from ..lines import page_lines, zoom_capacity
    recs = page_lines(alto_for_lines(refs[0], a.root, _store_dir(a)), a.root,
                      ref=refs[0])
    caps = zoom_capacity([int(r["width"]) for r in recs if r.get("width")],
                         [int(r["height"]) for r in recs if r.get("height")],
                         overlap=a.overlap, client_w=a.client_w,
                         sheet_h=a.sheet_h, dpi=text_dpi(a.root),
                         footer_h={a.zoom: footer.height if footer else 0,
                                   **({ZOOM: _key_h(a, ZOOM)}
                                      if first and a.zoom != ZOOM else {})})
    here = next((c for c in caps if c["zoom"] == a.zoom), None)
    if first:
        for row in caps:
            click.echo(
                f"  {row['zoom']}x: one crop comes back with ~{row['covers_pct']}% "
                f"of a line whatever you ask for, and {row['points_per_sheet']} of "
                f"them fit one sheet. A whole line is {row['full_strips']} strips.",
                err=True)
        click.echo(
            f"\nSeveral places go in ONE call — `reading zoom {refs[0]} 11@70 13@40 "
            f"23@60` is one command, one sheet and one image, where three calls are "
            f"six turns. {(here or {}).get('points_per_sheet', 0)} places fit a "
            f"sheet at {a.zoom}x: batch every doubt you already have before reading "
            "any, and one line may be named twice (`1@0 1@100`) for its two ends.",
            err=True)
    # A span narrower than a strip is widened to the window regardless, so asking for one
    # buys nothing.
    asked = parse_spans(spec) if spec else {}
    narrow = sorted(i for i, places in asked.items()
                    for lo, hi in places
                    if lo != hi and hi - lo < (here or {}).get("covers_pct", 0))
    if narrow and here:
        click.echo(
            f"\n{len(narrow)} span(s) narrower than one crop at {a.zoom}x "
            f"(lines {', '.join(map(str, narrow[:8]))}): they were widened to "
            f"~{here['covers_pct']}% anyway. Name the point instead — `N@60` "
            "centres a crop there and asks you for one number, not two.",
            err=True)
    if a.zoom == ZOOM_MAX:
        click.echo(
            f"\n{ZOOM_MAX}x is the ceiling, and it is for one mark on one word — "
            "a diacritic whose shape is the whole question. There is no source "
            "detail above it, so a second call at the same scale on the same ink "
            "returns the same picture and answers nothing new. If this crop did "
            "not settle it, the next move is a different question, or `note` "
            "saying it is unresolved. Not a comparison with another unsettled "
            "glyph on the page: a reader who has just said it cannot read this "
            "one is the last one who should go looking for a difference between "
            "two unknowns. The glyph key under the sheet is not that — it is the "
            "face's print of each letter, cut from ratified lines — and reading "
            "the ink against its row is the comparison this step is for.",
            err=True)
        if footer is None and a.key_sets is None:
            from .. import glyph_key
            key = glyph_key.load(a.root)
            sets = key["sets"] if key else []
            if sets:
                click.echo(
                    "No key on this sheet: at 4x name the set the question is about, "
                    "`--key " + ",".join(s["id"] for s in sets[:2]) + "` — the sets "
                    "are " + "; ".join(f"{s['id']} {s['label']}" for s in sets) + ".",
                    err=True)
    return 0


def _key_h(a, zoom: int) -> int:
    """The height the default key takes on a sheet at `zoom`, for the capacity line."""
    from .. import glyph_key
    f = glyph_key.footer(a.root, zoom, a.client_w, None if zoom != ZOOM_MAX else [])
    return f.height if f is not None else 0


def run_key(a) -> int:
    """Render the glyph key, or a ruler over one ratified line."""
    from .. import glyph_key
    out_dir = a.root / glyph_key.KEY_DIR
    if a.ruler:
        ref, n = norm_ref(a.ruler[0]), int(a.ruler[1])
        img, rec = glyph_key.ruler(ref, n, a.root, a.zoom, ZOOM_CLIENT_W)
        dest = a.out or out_dir / f"ruler-{ref}-l{n}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest)
        out(a, [{"ref": ref, "line": n, "text": rec.get("text") or "",
                 "image": str(dest)}])
        return 0
    key = glyph_key.load(a.root)
    if key is None:
        raise glyph_key.GlyphKeyError(
            f"no {glyph_key.KEY} at {a.root} or its workspace: this text has no key")
    chosen = glyph_key.choose(key, list(a.sets) or None)
    img = glyph_key.strip(a.root, a.zoom, ZOOM_CLIENT_W, chosen, drafts=True,
                          note=f"KEY at {a.zoom}x — DRAFT cells are not yet ruled "
                               "and no zoom sheet carries them")
    dest = a.out or out_dir / f"key{a.zoom}.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    out(a, [{"set": c["set"], "default": c["set"] in key["default"],
             "glyph": c["glyph"], "note": c["note"],
             "ref": c["ref"], "line": c["line"], "x": f"{c['x'][0]}-{c['x'][1]}",
             "ruled": c.get("ruled") or "DRAFT"}
            for s in chosen for c in s["cells"]])
    click.echo(f"key -> {dest}", err=True)
    return 0


def _pending_review(root: Path) -> list[str]:
    """The adjudication queue: pages holding a proposal and no decision, and pages whose
    decision is a doubt pass's alone (`review.is_partial`)."""
    from ..paths import decisions_path, page_refs_under, proposal_path
    from ..review import is_partial
    return [r for r in page_refs_under(root)
            if proposal_path(r, root).exists()
            and (not decisions_path(r, root).exists() or is_partial(r, root))]


def _review_html(ctx: dict) -> str:
    """The standalone review page, rendered from the template the server uses so the two
    cannot drift."""
    from ..web import STATIC, templates

    return templates.get_template("review/page.html").render(
        **ctx, base="", static="", request=None, inline={
            "css": (STATIC / "css" / "review.css").read_text(encoding="utf-8"),
            # Both halves, in load order: without the shared one there is no keyboard.
            "js": "\n".join((STATIC / "js" / n).read_text(encoding="utf-8")
                            for n in ("review-kbd.js", "review.js")),
        })


def run_review(a) -> int:
    from ..layout import prose_stands, readings_publish
    from ..web import Sessions
    from ..web import serve as web

    items = None
    if getattr(a, "doubts", False):
        refs = page_refs(a) or _pending_review(a.root)
        items = doubt_items(refs, a.root)
        if not items:
            print(f"no doubt lines on {' '.join(refs)}: nothing for a doubt pass. "
                  f"Review the pages whole: `harness reading review {' '.join(refs)}`.",
                  file=sys.stderr)
            return 0
    elif getattr(a, "issues", None):
        # `page_refs` refuses refs alongside `--issues`, and exclusive() refuses `--html`.
        src = (sys.stdin.read() if a.issues == "-"
               else Path(a.issues).read_text(encoding="utf-8"))
        try:
            items = parse_issues(src)
        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 2
    if items:
        # Every ref must already be adjudicated, checked here rather than at the save. Except
        # under `prose_stands`, where the save is a partial decision
        # (`review.is_partial`), and `readings_publish`, where the unlisted lines stay a
        # model's.
        bad = [] if prose_stands(a.root) or readings_publish(a.root) else [
            r for r in dict.fromkeys(i["ref"] for i in items)
            if not decisions_path(r, a.root).exists()]
        if bad:
            print("ERROR: no decision.json for " + ", ".join(bad)
                  + " — an issue list patches an adjudicated page and cannot make "
                    "one. Saving would write the proposal's text for every line "
                    "nobody listed, which reads downstream as a human having "
                    "accepted them. Adjudicate first: "
                    f"`harness reading review {bad[0]}`.", file=sys.stderr)
            return 2
        refs = list(dict.fromkeys(i["ref"] for i in items))
    else:
        refs = page_refs(a) or _pending_review(a.root)
    if not a.html:
        for r in refs:
            _page_link(a, r)
        # Every ref's ALTO is looked up before the socket is bound: a missing one would
        # otherwise surface as a 500 on navigation, its traceback in the server's log.
        queue = list(dict.fromkeys(norm_ref(r) for r in refs))
        with progress("resolving the queue") as tick:
            gone = [(r, alto_for_lines(r, a.root, _store_dir(a)))
                    for r in ptrack(queue, tick)]
        gone = [(r, p) for r, p in gone if not p.exists()]
        if gone:
            other = "gt" if "mz" in _store_dir(a) else "mz"
            print("ERROR: no ALTO in this store for "
                  + ", ".join(f"{r} ({p})" for r, p in gone)
                  + f" — review reads --store mz by default; try --store {other}, "
                    "or `harness ocr predict` to write the prediction.",
                  file=sys.stderr)
            return 2
        session = {"queue": queue, "store": _store_dir(a), "font": a.font,
                   "font_size": a.font_size, "box_lines": a.box_lines,
                   "issues": items or []}
        # The issue list is a document of its own, so it lands at `/issues`. The URL may
        # already end in a slash.
        def _home(url: str) -> str:
            return f"{url.rstrip('/')}/issues" if items else url

        joined = web.handoff("review", session, port=a.port, root=a.root)
        if joined:
            import webbrowser

            what = (f"{len(items)} flagged lines across {len(queue)} pages"
                    if items else " ".join(queue))
            print(f"review {what} -> {_home(joined)}   "
                  "(joined the running server)")
            webbrowser.open(_home(joined))
            return 0
        if items:
            banner = [f"review {len(items)} flagged lines across "
                      f"{len(queue)} pages -> "
                      f"{web.url_for('review', path='/issues', port=a.port)}   "
                      "(Save all, then ctrl-c)"]
            banner += [f"  {i['ref']}:{i['index']}  {i['issue']}" for i in items]
            if getattr(a, "doubts", False):
                whole = page_refs(a) or _pending_review(a.root)
                banner += ["then the page go-over: harness reading review "
                           + " ".join(whole)]
            # `open_at`, not the editor's registered `home`, which is the page-at-a-time
            # queue.
            web.serve("review", a.root,
                      Sessions(root=a.root, by_editor={"review": session}),
                      banner=banner, open_at="/issues",
                      ports={"review": a.port} if a.port else None)
            return 0
        banner = [f"review {' '.join(queue)} -> "
                  f"{web.url_for('review', port=a.port)}   "
                  "(Done button on the page, or ctrl-c)"]
        # Say which pages arrive already adjudicated, before the reviewer opens one.
        banner += [f"decisions -> {decisions_path(r, a.root)}"
                   f"{'   (already present)' if decisions_path(r, a.root).exists() else ''}"
                   for r in queue]
        web.serve("review", a.root,
                  Sessions(root=a.root, by_editor={"review": session}),
                  banner=banner, ports={"review": a.port} if a.port else None)
        return 0
    if a.html:
        for r in refs:
            _page_link(a, r)
            dest = html_path(r, a.root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            # `crop_base` defaults to the directory beside the file, so the page references
            # its crops as `crops/…` and works opened off the filesystem.
            dest.write_text(
                _review_html(page_context(r, a.root, _store_dir(a), font=a.font,
                                          font_size=a.font_size,
                                          box_lines=a.box_lines)),
                encoding="utf-8")
            print(f"{dest}: review page for {r}")
    return 0


def run_restore(a) -> int:
    from ..review import restore_skip, standing

    refs = page_refs(a)
    sweep = getattr(a, "all", False)
    if sweep:
        from ..paths import decisions_path, page_refs_under
        # A page with no decision is still a candidate where its prose stands on
        # the reading (`prose_stands`); `restore_skip` says whether all of it does.
        def candidate(r: str) -> bool:
            try:
                return decisions_path(r, a.root).exists() or bool(standing(r, a.root))
            except ValueError:
                return True             # an unreadable proposal: refused by name below
        refs = [r for r in page_refs_under(a.root) if candidate(r)]
    # **Every named page is checked before any page is written**: `restore` with
    # `commit=False` makes every refusal and touches nothing. In a sweep a refused page is
    # reported and the rest go on, as in `publish`.
    if a.commit and len(refs) > 1 and not sweep:
        with progress("previewing") as tick:
            for r in ptrack(refs, tick):
                restore(r, a.root, _store_dir(a), a.force, commit=False)
    pairs, skipped, refused = [], [], []
    with progress("restoring" if a.commit else "checking") as tick:
        for r in ptrack(refs, tick):
            if not sweep:
                pairs.append((r, restore(r, a.root, _store_dir(a), a.force, a.commit)))
                continue
            # A sweep asks `restore_skip` and passes `force` where it says go, since the
            # bare guard would refuse every page already in gt/ocr/. A named ref keeps
            # the guard.
            try:
                if why := restore_skip(r, a.root, a.force):
                    skipped.append({"ref": r, "why": why})
                    continue
                pairs.append((r, restore(r, a.root, _store_dir(a), True, a.commit)))
            except (ValueError, OSError) as e:
                refused.append({"ref": r, "why": str(e)})
    # One ref prints two documents, the report and its edits. Several go through the general
    # split: counts in the row, each list its own ref-keyed table.
    if len(pairs) == 1 and not sweep:
        rep = pairs[0][1]
        out(a, {k: v for k, v in rep.items() if k != "edits"})
        if rep.get("edits"):
            out(a, rep["edits"], "edits")
    else:
        out_per_ref(a, pairs)
    if skipped:
        out(a, skipped, "skipped")
    if refused:
        out(a, refused, "refused")
        return verdict(a, 1, f"{len(refused)} page(s) refused")
    return 0


def _publishable(root: Path) -> list[str]:
    """Pages with a reading and no ground truth: what `readings_publish` is about."""
    from ..paths import page_refs_under, proposal_path
    from ..readings import GT_STORE
    held = set(all_refs(root, GT_STORE))
    return [r for r in page_refs_under(root)
            if r not in held and proposal_path(r, root).exists()]


def run_publish(a) -> int:
    from ..readings import estimate

    # The estimate is over the whole text, whatever was named, because the stop is.
    est = estimate(a.root)
    refs = page_refs(a) or _publishable(a.root)
    out(a, est, "sample")
    if est["state"] == "stop":
        return verdict(a, 1, "the checked sample is worse than `max_error` allows: "
                             "nothing is published until the readings are better")
    # Every page is checked before any is written. A sweep reports a page it cannot lay and
    # goes on; exit 1 says there was one.
    refused, ready = [], []
    with progress("checking") as tick:
        for r in ptrack(refs, tick):
            try:
                rep = restore(r, a.root, _store_dir(a), reading=True)
                bad = rep["geometry_drift"] or rep["text_mismatch"]
                if bad:
                    raise ValueError(f"{r}: does not read back as laid at {bad[:6]}")
                ready.append((r, rep))
            except (ValueError, OSError) as e:
                refused.append({"ref": r, "why": str(e)})
    if a.commit and (not refused or a.all):
        with progress("publishing") as tick:
            for r, _ in ptrack(ready, tick):
                restore(r, a.root, _store_dir(a), commit=True, reading=True)
    if ready:
        out(a, [{"ref": r, "lines": rep["lines"], "unreviewed": len(rep["stood"]),
                 "ruled": rep["lines"] - len(rep["stood"])} for r, rep in ready],
            "pages")
    if refused:
        out(a, refused, "refused")
        return verdict(a, 1, f"{len(refused)} page(s) refused")
    return verdict(a, 0, f"{len(ready)} page(s) " +
                   ("published" if a.commit else "ready; --commit writes them"))


def run_triage(a) -> int:
    from collections import Counter

    from ..readings import estimate, queue, triage
    est = estimate(a.root)
    refs = page_refs(a) or _publishable(a.root)
    with progress("reading the proposals") as tick:
        items = [i for r in ptrack(refs, tick) for i in queue([r], a.root)]
    if a.issues:
        for i in items:
            print(f"{i['ref']}:{i['index']}  {i['issue']}")
        return 1 if est["state"] == "stop" else 0
    classes = Counter(c for r in refs for c in triage(r, a.root).values())
    out(a, {"pages": len(refs), "lines": sum(classes.values()),
            **{c: classes[c] for c in ("flagged", "tier1", "sample", "plain")},
            "waiting": len(items)})
    out(a, est, "sample")
    if est["state"] == "stop":
        return verdict(a, 1, "the sample's error rate is over `max_error`")
    return verdict(a, 0, "the sample is within `max_error`" if est["state"] == "pass"
                   else "too few sampled lines are ruled on to say")


def run_corrections(a) -> int:
    # An aggregate: one report, however many pages are named.
    refs = page_refs(a) or None
    with progress("reading decisions") as tick:
        rep = corrections(a.root, refs=refs, since=a.since, tick=tick)
    if a.min > 1:
        rep["changes"] = [c for c in rep["changes"] if c["count"] >= a.min]
    out(a, rep)
    return 0


def run_clean(a) -> int:
    refs = page_refs(a)
    if not refs:
        from ..paths import page_refs_under
        refs = page_refs_under(a.root)
    with progress("cleaning") as tick:
        rows = [(r, clean(r, a.root)) for r in ptrack(refs, tick)]
    out_per_ref(a, rows)
    return 0


def run_lookup(a) -> int:
    from ..refs import norm_ref
    with progress("indexing the corpus") as tick:
        # A page's own reading is no evidence about it.
        idx = (index(a.root, exclude=norm_ref(a.for_ref), tick=tick, over="read")
               if a.for_ref else None)
        r = search(list(a.queries), a.root, min_pages=a.min_pages,
                   context=a.context, idx=idx, tick=tick)
    if a.for_ref:
        from ..lookup import record_lookup
        record_lookup(norm_ref(a.for_ref), a.root, list(a.queries), r)
    out(a, [{k: v for k, v in r.items() if k not in ("matches", "context")}],
        name="scope")
    out(a, r["matches"], name="matches", heading=True)
    out(a, r["context"], name="context", heading=True)
    return 0


def run_sync(a) -> int:
    out(a, [{"agent": r["agent"],
             # A missing agent file is no contract at all, not zero stale blocks.
             "stale": "ABSENT" if not r["exists"] else len(r["updated"]),
             "sources": ", ".join(r["updated"]) or "—",
             "commit": bool(a.commit)}
            for r in sync_all(repo_root(), commit=a.commit)], name="transclusions")
    return 0


def run_context(a) -> int:
    out(a, build_context(a.ref, a.root))
    return 0


def _beside_machine(a) -> int:
    refs = page_refs(a) or _pending_review(a.root)
    # The span diff measures a proposal against a *second witness*. Where the store
    # resolves to the ground truth the proposal itself produced, it would compare a file
    # with its own source and report a clean page, so refuse (docs/decisions.md, "What the
    # firewall is not"). Checked for **every** ref before any table is printed, and reported
    # after the bar, which would redraw over it on stderr.
    collapsed = []
    with progress("checking witnesses") as tick:
        for r in ptrack(refs, tick):
            src = alto_for_lines(r, a.root, _store_dir(a))
            gt = a.root / "gt" / "ocr" / f"{stem_for(r, a.root)}.xml"
            if src.exists() and gt.exists() and src.resolve() == gt.resolve():
                collapsed.append((r, src, gt))
    if collapsed:
        r, src, gt = collapsed[0]
        print(f"ERROR: {src} resolves to the ground truth for {r} ({gt}), so "
              "a proposal diff against it would compare that reading with "
              "itself and report no differences. The span diff needs an "
              f"independent witness — `--store mz` is one, or use `harness "
              f"reading review {r}` to adjudicate.", file=sys.stderr)
        return 1
    # Two key sets, two tables, each pooled across refs so it parses as one document.
    sums, queues = [], []
    with progress("diffing") as tick:
        for r in ptrack(refs, tick):
            spans = page_spans(r, a.root, _store_dir(a))
            n = len(page_lines(alto_for_lines(r, a.root, _store_dir(a)), a.root,
                               ref=r))
            sums.append((r, summary(spans, n)))
            queues.append((r, spans if a.spans else group_spans(spans)))
    out_per_ref(a, sums)
    out_per_ref(a, queues, "spans" if a.spans else "groups")
    return 0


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


def _path(a, ref: str | None = None) -> Path:
    return a.path or proposal_path(ref or a.ref, a.root)


def run_check(a) -> int:
    if a.commit and not a.text:
        raise click.UsageError("--commit goes with --text: a proposal is not written here")
    if a.decisions and not a.pool:
        raise click.UsageError("--decisions goes with --pool")
    if a.text:
        return _check_text(a)
    if a.pool:
        with progress("reading the corpus") as tick:
            rep = marks_report(_proposals(a), a.root, decisions=a.decisions, tick=tick)
        out(a, rep)
        return 0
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
    _draw_pairs(a, refs, lex)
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
                 "is measurement, not a fault — look, keep a word that stands with `as_printed`, and "
                 "go on")
    else:
        means = "clean — no defects, no advisories"
    return verdict(a, 1 if gating else 0, means)


def _draw_pairs(a, refs, lex) -> None:
    """Each new word over the one it is near, each ordinary word the reader changed from the
    draft, and each line's end it has a mark at that the draft lacks, on one image a page."""
    from ..line_order import gt_alto
    from ..proposal_check import added_ends, changed_words, new_forms
    from ..strips import write_pairs
    for r in refs:
        if gt_alto(r, a.root).exists():
            continue
        lines = json.loads(_path(a, r).read_text(encoding="utf-8")).get("lines", {})
        if not (asked := new_forms(lines, a.root, lex)
                + changed_words(lines, r, a.root) + added_ends(lines, r, a.root)):
            continue
        sheets, drawn = write_pairs(r, a.root, asked)
        log_call(r, "pairs", a.root, **drawn)
        for sheet in sheets:
            print(f"{r}: each word asked about above, off the scan: {sheet}",
                  file=sys.stderr)


def run_blind(a) -> int:
    from .. import strips
    places = [t for t in a.ref if "@" in t]
    a.ref = [t for t in a.ref if "@" not in t]
    refs = _proposals(a)
    if a.value is not None or places or a.by:
        if len(refs) != 1 or len(places) != 1 or a.value is None or not a.by:
            raise click.UsageError("an answer is one page, one PLACE, --value and --by")
        strips.record(refs[0], a.root, places[0], a.value, a.by)
        # Nothing of the first reading: this is the second reader's own screen.
        out(a, [{"ref": refs[0], "place": places[0], "kept": a.value}], "answer")
        return 0
    with progress("reading the proposals") as tick:
        words = [w for r in ptrack(refs, tick) for w in strips.kept(r, a.root)]
    out(a, words, "words")
    for r in refs:
        if waiting := [w for w in words if w["ref"] == r and w["agrees"] is None]:
            sheets, drawn = strips.write_blind(r, a.root, waiting)
            log_call(r, "blind", a.root, **drawn)
            click.echo(f"\nPROMPT for one blind-reader:\n"
                       f"{strips.prompt(r, a.root, waiting, sheets)}", err=True)
    return 0


def _check_text(a) -> int:
    """`check --text`: the decisions against `gt/ocr/`, the commas at line ends against the
    draft, then the words set two ways."""
    from ..line_order import gt_alto
    from ..paths import page_refs_under
    from ..proposal_check import gt_commas
    from ..review import sync_decisions
    named = set(page_refs(a))
    refs = sorted(named) or [r for r in page_refs_under(a.root)
                             if gt_alto(r, a.root).exists()]
    rows, commas = [], []
    with progress("syncing" if a.commit else "checking") as tick:
        for r in ptrack(refs, tick):
            rows += sync_decisions(r, a.root, a.commit)
            commas += gt_commas(r, a.root)
    out(a, rows, name="drift")
    out(a, commas, name="commas the draft lacks", heading=True)
    # The fold is the whole book's, so a pair set on two pages is found from either.
    twice = gt_conflicts(a.root)["conflict"]
    if named:
        twice = [r for r in twice if r["ref"] in named]
    out(a, with_key(twice, a.root), name="spelled two ways", heading=True)
    left = [r for r in rows if not r["synced"]]
    if left:
        return verdict(a, 1, f"{len(left)} decision(s) differ from gt/ocr/: restore "
                             "the page if the decision is the later act, else --commit")
    if commas:
        return verdict(a, 1, f"{len(commas)} line(s) of gt/ocr/ end in a comma the draft "
                             "lacks: look at `reading zoom REF LINE@100` for each")
    return verdict(a, 0, f"synced {len(rows)} decision(s) to gt/ocr/" if rows
                   else "every decision says what its gt/ocr/ line says")


def run_set(a) -> int:
    if a.fix:
        if a.line is not None or a.value is not None or a.values or a.old is not None:
            raise click.UsageError("--fix goes over the whole proposal, on its own")
        out(a, fix_proposal(_path(a), a.root))
        return 0
    if (a.old is None) != (a.new is None):
        raise click.UsageError("--old and --new go together")
    if a.old is not None:
        if a.line is None:
            raise click.UsageError("--old changes one line's field, so it needs a LINE")
        if a.value is not None or a.values:
            raise click.UsageError("--old changes part of a field and --value the whole: "
                                   "give one")
        out(a, replace_in_field(_path(a), a.line, a.field, a.old, a.new, a.which, a.root))
        return 0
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
                 if not str(k).isdigit()
                 or not isinstance(v, (str, dict) if a.field in PAIRS else str))
    if bad:
        raise ValueError(f"{', '.join(bad[:5])}: every key is a line index and "
                         "every value is the field's text"
                         + (", or its pairs as an object" if a.field in PAIRS else ""))
    out(a, set_proposal_fields(_path(a), values, a.field, a.root))
    return 0


def run_counts(a) -> int:
    for kind in dict.fromkeys(a.kinds):
        with progress(f"counting {kind}") as tick:
            rows = COUNTS[kind](a.root, tick=tick)
        out(a, with_key(rows, a.root) if kind == "native" else rows, name=kind,
            heading=len(set(a.kinds)) > 1)
    return 0


def run_witness(a) -> int:
    if a.wid is None:
        if a.differ:
            raise click.UsageError("--differ goes with --witness")
        return _beside_machine(a)
    if a.spans or a.all:
        raise click.UsageError("--witness takes named pages, and no --spans")
    from ..witness import WitnessError, compare

    for ref in page_refs(a):
        try:
            rec = compare(ref, a.root, a.wid)
        except WitnessError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 2
        lines = rec.pop("lines")
        b_lines = rec.pop("b_lines")
        out(a, rec)
        rows = [{**x, "native": " ".join(x["native"])} for x in lines
                if not a.differ or x["agree"] in ("differ", "alone") or x["native"]]
        out(a, rows, "lines")
        if b_lines:
            out(a, [{**x, "native": " ".join(x["native"])} for x in b_lines], "b_only")
    return 0


def run_queue(a) -> int:
    """Write the batch, print the one prompt, or refuse naming the fix.

    The prompt goes to stdout as plain text, never through a table that might wrap or
    truncate it; everything operational goes to stderr, so a pipe carries the prompt alone.
    """
    from ..dispatch import Unready, queue_refs, reading_track
    refs = page_refs(a)
    if a.order:
        from ..reading_order import order
        with progress("measuring"):
            rep = order(a.root, refs or None)
        out(a, [rep["summary"]], name="summary")
        rows = rep["pages"][:a.limit] if a.limit else rep["pages"]
        out(a, rows, name="pages", heading=True)
        return 0
    if a.limit is not None:
        raise click.UsageError("--limit goes with --order")
    if not refs:
        raise click.UsageError("name the pages of the batch, or --order for the pages "
                               "still unread")
    try:
        rec = queue_refs(refs, a.root, note=a.note, track=reading_track(a.root))
    except Unready as e:
        raise click.ClickException(str(e)) from None
    if getattr(a, "json", False):
        out(a, [rec])
        return 0
    click.echo(rec["prompt"])
    n = len(rec["queued"])
    if rec["resynced"]:
        click.echo(
            f"\nthe reader's transcluded contract was out of date and has been "
            f"rewritten from {', '.join(rec['resynced'])}. The agent file is "
            "tracked: commit it, or the next clone dispatches readers against "
            "the old text.", err=True)
    click.echo(
        f"\nqueued {n}: {', '.join(rec['queued'])}. Send the prompt above to "
        f"{n} readers, UNEDITED and IDENTICAL — it names no page, and identity "
        "is what lets them share a cached context. Each takes its own ref off "
        "the queue. Stagger the first launch about ten seconds so it writes the "
        "context the rest read; `reading reconcile` checks what came back.", err=True)
    # The readers start in this shell's directory, and their contract's relative `--root`
    # resolves only from the repo root. A warning, not a refusal: the batch is valid
    # either way.
    if Path.cwd().resolve() != repo_root():
        click.echo(
            f"\nWARNING: this shell is in {Path.cwd()}, not the repo root "
            f"({repo_root()}). The readers start where you are, and their "
            "`--root jesup/…` resolves only from the root: `cd` there before "
            "you spawn them.", err=True)
    return 0


def run_calls(a) -> int:
    """The ledger of images each page's reading opened, and its counts. Reports, never
    gates. `repeats` separates a careful page (seven crops over seven lines) from a search
    (seven over two)."""
    from ..calls import calls_path
    from ..paths import page_dirs
    refs = page_refs(a) or [d.name for d in page_dirs(a.root)
                            if calls_path(d.name, a.root).exists()]
    with progress("summarising calls") as tick:
        summaries = [call_summary(r, a.root) for r in ptrack(refs, tick)]
    out(a, summaries)
    # The series only under named refs: over the corpus it would bury the per-page counts.
    if not page_refs(a):
        return 0
    # Without the boxes, which are for drawing the image again and not for reading.
    rows = [{"ref": norm_ref(r), **{k: v for k, v in c.items() if k != "boxes"}}
            for r in refs for c in read_calls(r, a.root)]
    if rows:
        out(a, {"log": rows}, "log")
    return 0


def _edges(a) -> dict[str, int]:
    return {"x0": a.x0, "x1": a.x1, "y0": a.y0, "y1": a.y1}


def run_add(a) -> int:
    from ..corrections import add_line
    out(a, add_line(norm_ref(a.ref), _edges(a), a.root, a.commit, withdraw=a.withdraw))
    return 0


def run_omit(a) -> int:
    from ..corrections import omit_ink
    out(a, omit_ink(norm_ref(a.ref), _edges(a), a.kind, a.note, a.root, a.commit,
                    by=a.by, withdraw=a.withdraw))
    return 0
