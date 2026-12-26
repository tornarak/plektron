"""`harness ocr` — the ALTO stores, the line instruments, and the correction loop.

`--store gt|mz` names the store a verb reads, `mz` where it is left out
(`DEFAULT_STORE_NAME`). A closed set and never a free path, which is how a check ends up
compared against its own input.

Writes name `gt/ocr/` explicitly, under `--commit`: `restore`, and the repairs to
a restored page's lines (`split`, `move`, `box`). A line the segmenter dropped is
given a box by a human in `edit`, into `gt/lines/`: geometry only, folded over
whichever store answers for the page.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import click

from ..calls import call_summary, log_call, read_calls
from ..layout import stem_for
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
    write_blot,
    write_line_crops,
    write_line_sheets,
    write_line_zoom,
    write_numbered_page,
)
from ..parallel import ptrack
from ..paths import (
    all_refs,
    clean,
    crops_dir,
    decisions_path,
    ensure_page_link,
    html_path,
    numbered_path,
    sheets_dir,
    zoom_dir,
)
from ..recognize import DEFAULT_REC_MODEL, DEFAULT_SEG_MODEL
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
)

STORE_HELP = ("which store to read: 'gt' is what a human has been through, 'mz' "
              "what the recognizer read")
STORES = {"gt": "gt/ocr", "mz": "mz/ocr"}
# **The default follows the lifecycle, not the census.** These verbs are used while a page
# has *only* a machine reading, and `gt/ocr/` is the loop's output; `restore` takes
# `mz/ocr/` as its skeleton. `--store gt` points one at ratified text, for a revision or for
# crops off ground truth. That a finished corpus is all in `gt/` is no reason to change it.
DEFAULT_STORE_NAME = "mz"
OUT_HELP =("write the images somewhere other than the page's own review/PP-NNN/ "
            "subdirectory — for a one-off comparison, not for the pass, whose "
            "files the other actions expect to find in the default place")


def _store(p):
    """`--store gt|mz`, resolved to a directory through `_store_dir`."""
    opt(p, "--store", type=click.Choice(tuple(STORES)), default=DEFAULT_STORE_NAME,
        help=STORE_HELP + f" [default: {DEFAULT_STORE_NAME}]")
    return p


def _store_dir(a) -> str:
    return STORES[getattr(a, "store", None) or DEFAULT_STORE_NAME]


CANON_REF = re.compile(r"^\d+-\d{3}$")


def ref_and_spec(a) -> tuple[list[str], str | None]:
    """Split `PP-NNN 11@70 13@40` into one ref and its line selection.

    One ref only, since the same line numbers name unrelated lines on another page.
    Tokens are joined with commas, so `11@70 13@40` and `11@70,13@40` are one request.

    A trailing token spelled like a canonical ref is refused: read as a line range,
    `ocr zoom 1-045 1-046` would silently render lines 1 through 46 of the first page.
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
    g = group(cli, "ocr", "the ALTO stores and the correction loop — "
              "line records, the dropped-line detector, crops and "
              "contact sheets, the browser review, and the write back "
              "into gt/ocr/",
              sections=("Reading a page", "The correction loop", "Recognition",
                        "The recognizer"), section="The passes")
    add = lambda name, **kw: action(g, name, globals()[f"run_{name.replace('-','_')}"], **kw)

    p = _store(add("pages", help="every ref with a page in the store read — "
              "mz by default, i.e. what the recognizer has read; --store gt for "
              "what a human has been through"))
    opt(p, "--show-store", is_flag=True,
                   help="a row per ref instead of a bare list: which of the two "
                        "real stores hold the page")

    p = _store(refs_arg(add("lines", help="per-line records for a page — line id, "
              "geometry and text, in reading order with empties kept. `index` is "
              "an identity, not a position: it stays what ALTO document order "
              "assigned, so labels are not consecutive in a banded listing"),
              all_="every page the store read holds"))
    opt(p, "--full", is_flag=True,
                   help="include baseline and polygon points, which are long "
                        "enough to make the table unreadable by default")

    _store(refs_arg(add("text", help="the page as plain text, one keyed line per "
           "line, in reading order with the empties dropped. The dump `ocr lines` "
           "was being run through jq for: the same reading, with the geometry and "
           "the identities taken off"),
           all_="every page the store read holds",
           extra=", and several print under a `# PP-NNN` heading each"))

    # **The pattern must be declared before the refs**: `ref` is variadic, and click hands
    # a variadic everything it can reach.
    p = add("grep", help="lines matching a regular expression, across whichever "
            "pages are named — the corpus text search `ocr lines --all | rg` was "
            "standing in for. The pattern is normalized to NFD before it "
            "compiles, so a composed character pasted from anywhere matches the "
            "decomposed text the store holds. **`grep` over the store's files "
            "is not this and will lie to you**: ALTO holds one word per "
            "`<String CONTENT=…>`, so a form the page prints sits in the file "
            "as several attributes with markup between them, and a literal "
            "search for it returns a clean zero that reads as *the corpus does "
            "not print this*. This assembles the line before matching")
    arg(p, "pattern", metavar="PATTERN")
    _store(refs_arg(p, all_="every page the store read holds"))
    opt(p, "-s", "--case-sensitive", is_flag=True,
        help="match case exactly. Folding is the default: a search is for "
             "whether the corpus prints a thing at all, and a form sought at "
             "the head of a sentence, in a heading, or mid-line differs by "
             "case alone. Reach for this where the case itself is the question")
    opt(p, "--context", type=int, default=0, metavar="N",
        help="lines of surrounding text per hit, on `lexicon lookup --context`'s "
             "reasoning — a form alone is a string, a form in its line is a "
             "sense. Context rows carry hit=false [0]")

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

    p = refs_arg(add("drift", help="every decision that does not say what its "
                     "gt/ocr/ line says: a correction made in one file and not the "
                     "other, which the next revision restore undoes. Exit 1 on any"),
                 all_="every page with ground truth and a decision")
    opt(p, "--commit", is_flag=True,
        help="write gt/ocr/'s text into each drifted decision, keeping what it "
             "read in its note — right only where gt/ocr/ is the later act; a "
             "decision not yet restored wants `ocr restore` instead")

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

    p = add("omit", help="rule a column of type on one page deliberately not "
            "transcribed — the Chukchi column of a parallel text — in "
            "gt/lines/_ink_exempt.json; `tei generate` sets a gap where it stands. "
            "Refused while a keyed line stands in the column. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    for edge, what in (("x0", "left"), ("x1", "right"), ("y0", "top"),
                       ("y1", "bottom")):
        opt(p, f"--{edge}", type=int, required=True, metavar="PX",
            help=f"the column's {what} edge, in raster coordinates")
    opt(p, "--note", required=True, metavar="TEXT",
        help="what stands there and who ruled it out")
    opt(p, "--commit", is_flag=True,
        help="write gt/lines/_ink_exempt.json; report otherwise")

    p = _store(add("edit", pageable=False,
               help="the line-correction editor in the browser: adopt a band "
                    "`gaps` found as a line, or rule it not type. The human end "
                    "of that detector, and `zones edit`'s sibling one stage "
                    "down. It draws and never keys — a recovered line's text is "
                    "adjudicated in `ocr review` and written by `restore`, like "
                    "any other line's"))
    refs_arg(p, all_="every page the store read holds — the editor walks them "
                     "with the arrow keys. Not every scan: this corrects lines a "
                     "segmentation missed, so a page with no ALTO has nothing to "
                     "be missing from",
             extra=", and several are the walk: the session opens at the first "
                   "and steps through the list with the arrow keys, `l` showing "
                   "it as a table. One ref is a page to start at, not the only "
                   "page reachable. `--all` walks the store, `--unsettled` "
                   "narrows that to the pages still carrying a band")
    opt(p, "--unsettled", is_flag=True,
                   help="narrow --all to the pages still carrying a band nobody "
                        "has settled. Measured now, not read from a saved list: a "
                        "work-list goes stale the moment a page is worked, and a "
                        "stale one is a claim about the corpus that nothing "
                        "checks. Costs a raster read per page")
    opt(p, "--port", type=int, default=8733, help="port for the editor")
    add_jobs(p)

    # **No `--all` on the image writers, deliberately**: crops and sheets are expensive, and
    # a reading pass wants them for the page it is on. `--out` is why they need
    # `one_page_only`: a second ref would overwrite the first page's files.
    p = _store(refs_arg(add("crops", help="one PNG per line, into review/PP-NNN/crops/")))
    opt(p, "--out", type=click.Path(path_type=Path), default=None, help=OUT_HELP)

    p = refs_arg(add("queue", help="validate a batch of pages and write it to the "
              "claim queue, then print the ONE prompt every reader of the batch "
              "gets. The prompt names no page — each reader takes its own ref with "
              "`ocr claim`, so the prompts are identical and the readers can share "
              "a cached context. Refuses a page that is not a restoration candidate "
              "— no zones, no prediction, or ground truth already present, which "
              "would collapse the two witnesses into one"))
    opt(p, "--note", default=None,
                   help="a sentence appended to the branch paragraph of every page "
                        "block in this batch, e.g. \"19 lines over 5 zones suggests "
                        "a sparse page, so the gap check matters more than usual "
                        "here\". Per-page notes want separate queue calls")

    p = refs_arg(add("order", help="the unread pages in the order that front-loads "
              "the lexicon: each step the page whose native forms not yet seen "
              "recur most on the other unread pages. Re-derived from the stores "
              "on every call, forms on pages in gt/ocr/ counting as seen, so the "
              "next batch is the next rows after each restore. Measurement — exit 0"),
                 all_="every text page with a text layer and no ground truth")
    opt(p, "--limit", type=int, default=None,
                   help="print only the first N pages [all]")

    add("claim", help="take the next unclaimed ref off the queue and print that "
        "page's block — the ref, and what the four-store survey found. Takes no "
        "ref: that is the point, the page arriving from a tool call rather than "
        "from a prompt that would then differ between siblings. Exit 1 when the "
        "queue is empty")

    p = refs_arg(add("reconcile", help="what the batch came back with — each named "
              "ref keyed, claimed with no proposal, or never claimed at all. Exit "
              "1 naming any that produced nothing: a page dealt twice or not at "
              "all is a valid ref and fails silently everywhere else"))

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
                    "`ocr sheets 1-048 7,20,22-26` or `ocr sheets 1-048 7 20 22-26`, "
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

    refs_arg(add("calls", help="every image this page's reading has opened, in "
             "order, with each zoom's stated reason — written by the tools, not "
             "recalled at the end. Paste it into your report rather than "
             "summarizing it: a tally reconstructed once the answer is known "
             "comes out flattering, and every report in the batch that prompted "
             "this understated its own by two to five times"),
             all_="every page that has a ledger — what the pass has spent, "
                  "page by page, which is the only view that shows one reader "
                  "as an outlier rather than as a number")

    p = _store(refs_arg(add("zoom", help="magnify selected places — overlapping strips "
              "at an integer scale, packed into as few sheets as the height "
              "budget allows, for the second look a contact sheet leaves open"),
              extra=", followed by the places to magnify: `ocr zoom 1-048 11@70 "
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
                        "by id (`ocr key` lists them): the face's own print of the "
                        "letters a reader confuses, cut from ratified lines, at the "
                        "sheet's scale. Default: the key's own `default` sets at 2x "
                        "(one row), none at 4x, where a set is a row to itself — "
                        "name the set the question is about. A text without a key "
                        "gets none")

    p = add("key", help="render the text's glyph key, config/glyph_key.json — the "
            "editor-ruled crops `ocr zoom` hangs under its sheets, drafts included "
            "and marked, for the editor to approve — or, with --ruler, one ratified "
            "line with ticks in ALTO coordinates to read a cell's x range off")
    opt(p, "--zoom", type=click.Choice(ZOOM_STEPS), default=ZOOM,
                   help=f"display px per source px, as `ocr zoom` delivers (default {ZOOM})")
    opt(p, "--set", "sets", multiple=True,
                   help="only this set, by id; repeatable [every set]")
    opt(p, "--ruler", nargs=2, default=None, metavar="REF N",
                   help="instead of the key, gt line N of REF with ticks every 10 "
                        "ALTO units, numbered every 50")
    opt(p, "--out", type=click.Path(path_type=Path), default=None,
                   help="output file (default review/_key/key{zoom}.png, or "
                        "review/_key/ruler-REF-lN.png)")

    p = _store(refs_arg(add("blot", help="write the page to scans/w-blotted/ with every "
              "line box and figure zone painted out, so whatever remains is "
              "uncovered by construction. The visual counterpart to `gaps`, and "
              "a check on it: nothing is thresholded here, only covered. Not to "
              "be confused with `zones blot`, which paints figures white for the "
              "segmenter to train on"),
              all_="every page the store read holds"))
    opt(p, "--force", is_flag=True,
                   help="repaint pages whose blot is already newer than their "
                        "ALTO. Only --all skips those; naming a page means it")
    opt(p, "--out", type=click.Path(path_type=Path), default=None,
                   help="output directory (default scans/w-blotted/ — a "
                        "corpus-level destination, unlike the other image "
                        "actions, because the blotted page is not review material)")
    opt(p, "--exemptions/--no-exemptions", default=True,
                   help="paint the bands a human ruled as well as the lines and "
                        "figures, both layers, so a finished page blots to a "
                        "near-blank leaf — the standard the recognition stage "
                        "exists to reach. --no-exemptions keeps the bare page, "
                        "which answers independently of anybody's judgement")
    add_jobs(p)

    # The diff needs an *independent* witness, and `gt/ocr/` is the file the proposal
    # produced; `run_diff` refuses that comparison.
    p = _store(add("diff", pageable=True,
               help="a span-level diff of each proposal against a second witness, "
                    "grouped by substitution class"))
    refs_arg(p, all_="every page holding a proposal and no decision — the "
                     "pending-adjudication queue")
    opt(p, "--spans", is_flag=True,
                    help="every span individually, not grouped by class")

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

    p = refs_arg(add("triage", help="the lines a human still owes a "
                 "`readings_publish` text — flagged, Tier-1, and the random "
                 "sample of the rest — as the list `ocr review --issues` serves, "
                 "and what the sample ruled on so far says about the lines nobody "
                 "reads. Exits 1 on `stop`"),
                 all_="every page holding a proposal and no gt/ocr/ page")
    opt(p, "--issues", is_flag=True,
        help="print the list alone, `PP-NNN:LINE why` a line, to pipe into "
             "`ocr review --issues -`")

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

    p = add("predict", help="raster to text in one pass — baseline segmentation "
            "and recognition over scans/w-figs-blotted/, written to mz/ocr/ as "
            "bare lines. Reads no zones. Never gt/ocr/. --all sweeps every text "
            "page and resumes where it stopped")
    refs_arg(p, all_="every page not ruled a leaf",
             extra=", and several go through one process — both models load once, "
                   "which is most of the cost")
    opt(p, "--force", is_flag=True,
                   help="re-run over pages already in mz/ocr/ — the file records "
                        "both models' sha256, which is the store's only witness "
                        "to what produced it, so a rerun replaces that record")
    opt(p, "--itinerary", metavar="LST",
                   help="recognize over a work-list rather than the whole store")
    opt(p, "--seg-model", default=DEFAULT_SEG_MODEL,
                   help=f"the baseline segmentation model [{DEFAULT_SEG_MODEL}]")
    opt(p, "--rec-model", default=DEFAULT_REC_MODEL,
                   help=f"the recognition model [{DEFAULT_REC_MODEL}]. Stock "
                        "CATMuS reads ~91%% of the ASCII and 0%% of the "
                        "transcription inventory — a witness to geometry and to "
                        "English, and to nothing else")
    opt(p, "--device", default="auto", help="torch device [auto]")
    # Processes here, where the other `--jobs` are threads: the cost is CPU-side
    # vectorization inside kraken. The default is capped by free VRAM as well as by cores,
    # since each worker holds ~1.4 GB of CUDA context.
    add_jobs(p)

    p = add("import", help="the source PDF's own text layer into mz/ocr/, as "
            "ALTO shaped like predict's — for a text whose PDFs carry a usable "
            "OCR layer. Rows rebuilt from the layer's fragments by rule; boxes in "
            "master pixels. Never gt/ocr/")
    refs_arg(p, all_="every page in scans/ not ruled exempt")
    opt(p, "--force", is_flag=True,
        help="re-import over a page already in mz/ocr/, whatever produced it")

    p = add("pair", help="pair each master page with its page in a witness copy, "
            "by the two text layers' words, never by index. A page matching two "
            "equally is named, never chosen: rule it in the witness's `map` in "
            "project.json")
    refs_arg(p, all_="every scan of the text")
    opt(p, "--witness", "wid", metavar="ID", required=True,
        help="the witness's id in project.json")
    opt(p, "--commit", is_flag=True,
        help="write the pairing to data/witness-ID.json — bare form only reports")

    p = add("witness", help="the master's lines beside a witness copy's, aligned "
            "by text, each marked same / spacing / differ / alone, with the native "
            "forms either copy reads under the text's keying rules")
    refs_arg(p)
    opt(p, "--witness", "wid", metavar="ID", required=True,
        help="the witness's id in project.json")
    opt(p, "--differ", is_flag=True,
        help="only the lines the copies disagree on, or that carry a native form")


def run_import(a) -> int:
    """No model loads, so one loop serves a page and a sweep alike."""
    from ..paths import all_scans
    from ..textlayer import TextLayerError, import_page
    from ..zones import is_exempt

    named = page_refs(a)
    refs = named or all_scans(a.root)
    pages, skips, refused = [], [], []
    with progress("importing") as tick:
        for i, ref in enumerate(refs, 1):
            if tick:
                tick(ref, i, len(refs))
            if not named and is_exempt(ref, a.root):
                skips.append({"ref": ref, "why": "ruled not a text page"})
                continue
            try:
                rec = import_page(ref, a.root, force=a.force)
            except (TextLayerError, OSError) as e:
                refused.append({"ref": ref, "why": str(e)})
                continue
            if "skipped" in rec:
                skips.append({"ref": ref, "why": rec["skipped"]})
            else:
                pages.append(rec)
    out(a, {"imported": len(pages), "skipped": len(skips), "refused": len(refused),
             "lines": sum(p["lines"] for p in pages)})
    if pages:
        out(a, pages, "pages")
    if skips:
        out(a, skips, "skips")
    if refused:
        out(a, refused, "refused")
    return 1 if refused else 0


def run_pair(a) -> int:
    """Measurement unless --commit; a named or unmatched page is not a failure."""
    from ..witness import WitnessError, pair, write

    try:
        with progress("pairing") as tick:
            res = pair(a.root, a.wid, page_refs(a) or None, tick)
    except WitnessError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    out(a, {"paired": len(res["map"]), "ruled": len(res["ruled"]),
            "ambiguous": len(res["ambiguous"]), "unmatched": len(res["unmatched"]),
            "empty": len(res["empty"]),
            "low": min(res["score"].values(), default=None)})
    if res["ambiguous"]:
        out(a, [{"ref": r, "candidates": " ".join(f"{c['page']}@{c['score']}" for c in cs)}
                for r, cs in res["ambiguous"].items()], "ambiguous")
    if res["unmatched"]:
        out(a, [{"ref": r} for r in res["unmatched"]], "unmatched")
    if a.commit:
        if page_refs(a):
            print("ERROR: --commit writes the whole pairing; run it with --all",
                  file=sys.stderr)
            return 2
        out(a, {"wrote": str(write(a.root, a.wid, res))})
    return 0


def run_witness(a) -> int:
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


def run_remark_eval(a) -> int:
    from ..recognize import remark_eval
    out(a, remark_eval(a.root, a.fraction, commit=a.commit))
    return 0


def run_assemble(a) -> int:
    from ..recognize import assemble
    with progress("assembling") as tick:
        rep = assemble(a.root, scratch=a.scratch, batch=a.batch, tick=tick)
    cmds = rep.pop("commands")
    out(a, rep)
    # Printed apart from the row so the block can be copied whole. Reported, never run: see
    # the action's help.
    out(a, [{"step": i, "command": c} for i, c in enumerate(cmds, 1)],
        "run these yourself")
    return 1 if rep["missing_blot"] else 0


def run_pages(a) -> int:
    refs = all_refs(a.root, _store_dir(a))
    if a.show_store:
        from ..recognize import presence
        out(a, presence(refs, a.root))
        return 0
    out(a, refs)
    return 0


def _store_refs(a) -> list[str]:
    """The pages this invocation works on: the ones named, or under `--all` every page the
    `--store` store holds."""
    return page_refs(a) or all_refs(a.root, _store_dir(a))


def run_lines(a) -> int:
    from ..lines import annexed_bands

    def one(r: str) -> list[dict]:
        recs = page_lines(alto_for_lines(r, a.root, _store_dir(a)), a.root, ref=r)
        # `annexed` counts the ruled bands naming this index. Non-zero means a human has
        # ruled the printed line wider than its box; a crop's padding carries the rest.
        annexed = annexed_bands(r, a.root)
        for rec in recs:
            rec["annexed"] = len(annexed.get(int(rec["index"]), []))
        if not a.full:
            # Dropped from every record, never some: a ragged key set collapses the table
            # to the verbose nested form (see emit.py).
            drop = ("baseline", "points")
            recs = [{k: v for k, v in rec.items() if k not in drop} for rec in recs]
        return recs

    with progress("reading lines") as tick:
        pairs = [(r, one(r)) for r in ptrack(_store_refs(a), tick)]
    out_per_ref(a, pairs)
    return 0


def _keyed_lines(a, ref: str) -> list[dict]:
    """One page's non-empty lines, in reading order. `ocr lines` keeps the empties: a box
    with nothing keyed in it is a fact about the segmentation."""
    recs = page_lines(alto_for_lines(ref, a.root, _store_dir(a)), a.root, ref=ref)
    return [rec for rec in recs if (rec.get("text") or "").strip()]


def run_text(a) -> int:
    from ..emit import emit_lines

    refs = _store_refs(a)
    with progress("reading text") as tick:
        pages = [(r, [rec["text"] for rec in _keyed_lines(a, r)])
                 for r in ptrack(refs, tick)]
    if getattr(a, "json", False):
        out(a, [{"ref": r, "lines": lines} for r, lines in pages])
        return 0
    # Plain lines, not a table: this is a pipe target. One page prints with no heading.
    for r, lines in pages:
        if len(pages) > 1:
            print(f"# {r}")
        print(emit_lines(lines))
    return 0


def run_grep(a) -> int:
    import unicodedata

    # NFD, as the store is: a composed `č` would match nothing and report a clean negative.
    # Never NFKC, which destroys two inventory glyphs (CLAUDE.md, "Encoding").
    pattern = unicodedata.normalize("NFD", a.pattern)
    try:
        rx = re.compile(pattern, 0 if a.case_sensitive else re.IGNORECASE)
    except re.error as e:
        raise ValueError(f"{a.pattern!r}: not a regular expression — {e}") from None
    if a.context < 0:
        raise ValueError("--context: a count of lines, so not negative")

    refs = _store_refs(a)
    rows: dict[tuple[str, int], dict] = {}
    hits = read = 0
    with progress("searching") as tick:
        for r in ptrack(refs, tick):
            recs = _keyed_lines(a, r)
            read += len(recs)
            for i, rec in enumerate(recs):
                if not rx.search(rec["text"]):
                    continue
                hits += 1
                lo = max(0, i - a.context)
                for j in range(lo, min(len(recs), i + a.context + 1)):
                    # One row per line where context windows overlap, and a line that is
                    # both a hit and another hit's context stays a hit.
                    key = (r, int(recs[j]["index"]))
                    if j == i or key not in rows:
                        rows[key] = {"ref": r, "index": recs[j]["index"],
                                     "zone": recs[j]["zone"], "hit": j == i,
                                     "text": recs[j]["text"]}
    # **The scope row prints on every run, empty result or not**: only `pages`/`store` tell
    # "the corpus does not say this" from "the pages searched do not".
    out(a, [{"pattern": a.pattern, "store": _store_dir(a), "pages": len(refs),
             "lines": read, "hits": hits}], name="scope", heading=True)
    out(a, list(rows.values()), name="matches", heading=True)
    return 0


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


def _page_link(a, ref: str | None = None) -> None:
    """Link the page's own raster into its working directory. A convenience, which
    `ocr clean` leaves; nothing is linked under `--out`.

    Pass `ref` wherever `a.ref` is a list."""
    if not getattr(a, "out", None):
        ensure_page_link(ref or a.ref, a.root)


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
    rows = [{"ref": norm_ref(r), **c} for r in refs for c in read_calls(r, a.root)]
    if rows:
        out(a, {"log": rows}, "log")
    return 0


def run_crops(a) -> int:
    refs = page_refs(a)
    one_page_only(a, {"out": "--out"}, refs)
    pairs = []
    with progress("cropping") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            pairs.append((r, write_line_crops(
                r, a.out or crops_dir(r, a.root), a.root, _store_dir(a))))
            log_call(r, "crops", a.root, images=len(pairs[-1][1]))
    out_per_ref(a, pairs)
    return 0


def run_queue(a) -> int:
    """Write the batch, print the one prompt, or refuse naming the fix.

    The prompt goes to stdout as plain text, never through a table that might wrap or
    truncate it; everything operational goes to stderr, so a pipe carries the prompt alone.
    """
    from ..dispatch import Unready, queue_refs, reading_track
    try:
        rec = queue_refs(page_refs(a), a.root, note=a.note,
                         track=reading_track(a.root))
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
        "context the rest read; `ocr reconcile` checks what came back.", err=True)
    # The readers start in this shell's directory, and their contract's relative `--root`
    # resolves only from the repo root. A warning, not a refusal: the batch is valid
    # either way.
    from ..layout import repo_root
    if Path.cwd().resolve() != repo_root():
        click.echo(
            f"\nWARNING: this shell is in {Path.cwd()}, not the repo root "
            f"({repo_root()}). The readers start where you are, and their "
            "`--root jesup/…` resolves only from the root: `cd` there before "
            "you spawn them.", err=True)
    return 0


def run_order(a) -> int:
    from ..reading_order import order
    refs = page_refs(a)
    with progress("measuring"):
        rep = order(a.root, refs or None)
    out(a, [rep["summary"]], name="summary")
    rows = rep["pages"][:a.limit] if a.limit else rep["pages"]
    out(a, rows, name="pages", heading=True)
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
            rows.append(write_numbered_page(
                r, a.out or numbered_path(r, a.root), a.root, _store_dir(a),
                gutter=a.gutter, font_size=a.font_size,
                zones=_zone_brackets(r, a.root, a.zones) if a.zones else None,
                zone_store=a.zones or ""))
            log_call(r, "numbered", a.root, images=1)
    out(a, rows)
    return 0


def run_sheets(a) -> int:
    refs, spec = ref_and_spec(a)
    one_page_only(a, {"out": "--out"}, refs)
    if spec and "@" in spec:
        raise click.UsageError(
            "ocr sheets shows whole lines and cannot honour a @ place; "
            "drop it here, or use `ocr zoom`, which can.")
    pairs = []
    with progress("building sheets") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            pairs.append((r, write_line_sheets(
                r, a.out or sheets_dir(r, a.root), a.root, _store_dir(a),
                per_sheet=a.per_sheet, sheet_h=a.sheet_h,
                only=parse_selection(spec) if spec else None)))
            log_call(r, "sheets", a.root, only=spec or "all",
                     images=len(pairs[-1][1]))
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
        "type in a labelled zone, so `ocr numbered` shows it whole and a contact "
        "sheet shows it larger; no crop of it has ever settled anything a "
        "composite did not. Read it off the rung you are already on, and if the "
        "printed number runs wider than its box, `ocr gaps` says so and you key "
        "what is printed. Re-run naming only the lines you have a letterform "
        "question about.")


def run_split(a) -> int:
    from ..corrections import split_line
    from ..refs import norm_ref
    try:
        rep = split_line(norm_ref(a.ref), a.index, a.at, a.before, a.root, a.commit)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_drift(a) -> int:
    from ..line_order import gt_alto
    from ..paths import page_refs_under
    from ..review import sync_decisions
    refs = page_refs(a) or [r for r in page_refs_under(a.root)
                            if gt_alto(r, a.root).exists()]
    rows = []
    with progress("syncing" if a.commit else "checking") as tick:
        for r in ptrack(refs, tick):
            rows += sync_decisions(r, a.root, a.commit)
    out(a, rows, name="drift")
    left = [r for r in rows if not r["synced"]]
    if not rows:
        return verdict(a, 0, "every decision says what its gt/ocr/ line says")
    if not left:
        return verdict(a, 0, f"synced {len(rows)} decision(s) to gt/ocr/")
    return verdict(a, 1, f"{len(left)} decision(s) differ from gt/ocr/: restore "
                         "the page if the decision is the later act, else --commit")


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


def run_omit(a) -> int:
    from ..corrections import omit_column
    from ..refs import norm_ref
    try:
        rep = omit_column(norm_ref(a.ref), a.x0, a.x1, a.y0, a.y1, a.note, a.root,
                          a.commit)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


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
    pairs = []
    with progress("zooming") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            pairs.append((r, write_line_zoom(
                r, a.out or zoom_dir(r, a.root),
                only=parse_spans(spec) if spec else None,
                zoom=a.zoom, window=a.window, overlap=a.overlap,
                sheet_h=a.sheet_h, client_w=a.client_w,
                store=_store_dir(a), root=a.root,
                smooth=a.smooth, footer=footer)))
            log_call(r, "zoom", a.root, reason=a.reason, zoom=a.zoom,
                     only=spec or "all", smooth=a.smooth,
                     images=len(pairs[-1][1]))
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
            f"\nSeveral places go in ONE call — `ocr zoom {refs[0]} 11@70 13@40 "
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


def run_edit(a) -> int:
    from ..web import Sessions
    from ..web import serve as web

    refs = page_refs(a)
    # Several refs *are* the walk, as in `zones edit`.
    walk = refs
    label = ""
    if getattr(a, "all", False):
        # The store's pages, not every scan: a page with no ALTO has no lines to be
        # missing from.
        walk = _store_refs(a)
        label = "every page the store holds"
    # Measured when asked, never a saved work-list: every page worked would make the file
    # wrong, and nothing would check it.
    if getattr(a, "unsettled", False):
        from ..parallel import pmap

        # `line_gaps` parses the ALTO, so it crashes on a page the store lacks.
        def _bands(r: str) -> list[dict]:
            if not alto_for_lines(r, a.root, _store_dir(a)).exists():
                return []
            return line_gaps(r, a.root, _store_dir(a))

        with progress("measuring ink") as tick:
            bands = pmap(_bands, walk, a.jobs if hasattr(a, "jobs") else 1, tick)
        walk = [r for r, bs in zip(walk, bands, strict=True)
                if any(not b["exempted"] for b in bs)]
        label = "unsettled"
        if not walk:
            print("no page has an unsettled band — nothing to edit")
            return 0
    start = walk[0] if walk else None
    if not start:
        print("ocr edit needs a page to start at: name one or more refs, or "
              "--all for the whole book (--unsettled narrows it to the pages "
              "still carrying a band)", file=sys.stderr)
        return 2
    session = {"start": start, "store": _store_dir(a), "itinerary": walk,
               "itinerary_name": label}
    # Try the running server before binding one: the editors share a process, so a second
    # verb hands its work over and opens a tab.
    joined = web.handoff("lines", session, open_at=f"/?ref={start}",
                         port=a.port, root=a.root)
    if joined:
        import webbrowser

        print(f"lines {start} -> {joined}   (joined the running server)")
        webbrowser.open(joined)
        return 0

    from ..corrections import lines_dir

    banner = [f"lines {start} -> "
              f"{web.url_for('lines', f'/?ref={start}', port=a.port)}"
              "   (Done button on the page, or ctrl-c)"]
    if walk:
        banner.append(f"itinerary {label}: {len(walk)} pages")
    banner.append(f"store -> {lines_dir(a.root)}")
    web.serve("lines", a.root, Sessions(root=a.root, by_editor={"lines": session}),
              banner=banner, open_at=f"/?ref={start}",
              ports={"lines": a.port} if a.port else None)
    return 0


def run_blot(a) -> int:
    refs = _store_refs(a)
    one_page_only(a, {"out": "--out"}, refs)
    from ..parallel import pmap

    dest = a.out or (a.root / "scans" / "w-blotted")

    # **Named pages are always repainted; only a sweep skips**, where the blot is newer than
    # the ALTO whose boxes it paints. `zones blot` skips nothing: see `zones.blot_all` for
    # what an mtime test there can and cannot see.
    def _stale(r: str) -> bool:
        if not (getattr(a, "all", False) and not a.force):
            return True
        src = alto_for_lines(r, a.root, _store_dir(a))
        painted = dest / f"{stem_for(r, a.root)}.png"
        return not (painted.exists() and src.exists()
                    and painted.stat().st_mtime >= src.stat().st_mtime)

    todo = [r for r in refs if _stale(r)]
    skipped = [r for r in refs if r not in set(todo)]
    with progress("blotting") as tick:
        done = pmap(lambda r: write_blot(r, dest, a.root, _store_dir(a),
                                         exemptions=a.exemptions),
                    todo, a.jobs, tick)
    out_per_ref(a, list(zip(todo, done, strict=True)))
    if skipped:
        out(a, {"skipped_fresh": len(skipped), "refs": " ".join(skipped)},
            "skipped_fresh")
    return 0


def _pending_review(root: Path) -> list[str]:
    """The adjudication queue: pages holding a proposal and no decision, and pages whose
    decision is a doubt pass's alone (`review.is_partial`)."""
    from ..paths import decisions_path, page_refs_under, proposal_path
    from ..review import is_partial
    return [r for r in page_refs_under(root)
            if proposal_path(r, root).exists()
            and (not decisions_path(r, root).exists() or is_partial(r, root))]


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
                  f"Review the pages whole: `harness ocr review {' '.join(refs)}`.",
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
                    f"`harness ocr review {bad[0]}`.", file=sys.stderr)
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
                banner += ["then the page go-over: harness ocr review "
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


def run_diff(a) -> int:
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
              f"ocr review {r}` to adjudicate.", file=sys.stderr)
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


def run_predict(a) -> int:
    """One page, or a resumable sweep. The import stays in here: it pulls in torch, which
    would slow the whole group."""
    from ..recognize import NO_BLOT, predict, predict_all, predict_skip
    from ..zones import load_itinerary

    named = page_refs(a)
    if len(named) == 1:
        # A named ref is `single`: it overrides the exempt skip, but not an existing file,
        # which takes `--force`.
        ref = named[0]
        why = predict_skip(ref, a.root, a.force, single=True)
        if why:
            print(f"{ref}: {why}", file=sys.stderr)
            return 1 if why == NO_BLOT else 0
        out(a, predict(ref, a.root, seg_model=a.seg_model,
                       rec_model=a.rec_model, device=a.device))
        return 0

    # Several named refs go through the sweep, so both models load once. `named=` carries
    # the single-page override with them.
    refs = named or (load_itinerary(a.itinerary, a.root) if a.itinerary else None)
    with progress("recognizing") as tick:
        rep = predict_all(a.root, refs, a.seg_model, a.rec_model, a.device,
                          a.force, named=bool(named), jobs=a.jobs, tick=tick)
    pages, skips, failures = rep.pop("pages"), rep.pop("skips"), rep.pop("failures")
    out(a, rep)
    # Separate tables, since their key sets differ (see emit.py).
    if pages:
        out(a, pages, "pages")
    if skips:
        out(a, skips, "skips")
    if failures:
        out(a, failures, "failures")
    # A page nobody could show the model is a gap in the run, as `zones predict` counts
    # it; one already read, or ruled no text page, is not.
    return 1 if failures or any(s["why"] == NO_BLOT for s in skips) else 0


