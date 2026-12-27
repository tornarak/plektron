"""`harness text` — the one text of a book, built from its lines (`harness/text.py`)."""
from __future__ import annotations

import sys

from ..parallel import ptrack
from ..render import progress
from ._common import action, arg, group, opt, out, page_refs, refs_arg


def register(cli):
    g = group(cli, "text", "the one text of a book, built from its lines: read it, "
              "and check it against them", section="The passes")
    p = action(g, "show", run_show,
               help="the page's text as built: a row per block, words joined and "
               "corrections applied. Writes nothing")
    refs_arg(p, all_="every page with a text")
    opt(p, "--words", is_flag=True,
        help="one row per word instead: what it reads, where it is printed, the "
        "join's verdict, and the print where an erratum corrected it")
    p = action(g, "grep", run_grep, anywhere=True,
               help="find a regular expression in the finished text of every book: words "
               "a line end broke are whole, misprints corrected, notes and captions in. A "
               "paragraph is one string, so a phrase is found across a line or a page and "
               "^ is a paragraph's start. A native form may be given by its key, as "
               "{ke'let}. --root keeps to one book, refs to those pages. Writes nothing "
               "that is tracked")
    arg(p, "pattern", metavar="PATTERN")
    refs_arg(p, extra="; none is every page")
    p.params[-1].required = False
    opt(p, "-s", "--case-sensitive", is_flag=True,
        help="match case exactly; a search ignores it otherwise")
    opt(p, "--print", "printed", is_flag=True,
        help="search the lines as they stand on the page instead, each by itself, "
        "misprints and running heads included")
    p = action(g, "check", run_check,
               help="the gate: puts each page's words back and compares them with "
               "its lines. Exit 1 on a character unaccounted for or a correction "
               "that could not be applied. Writes nothing")
    refs_arg(p, all_="every page with a text")
    p = action(g, "hyphens", run_hyphens,
               help="the words a line end broke whose hyphen nothing has settled, each "
               "with how the project's books print its two halves elsewhere: the "
               "evidence for a row in rulings/hyphen. Writes nothing")
    refs_arg(p, all_="every page with a text")


def _pages(a):
    """`(the book, the refs named)`; a ref with no text is a usage error."""
    from ..text import book as text_of
    refs = page_refs(a)
    book = text_of(a.root)
    if none := [r for r in refs if r not in book.refs]:
        print(f"no text: {', '.join(none)}. A page needs its lines and its zones",
              file=sys.stderr)
        raise SystemExit(2)
    return book, refs or book.refs


def _built(book, refs, label):
    with progress(label) as tick:
        for ref in ptrack(refs, tick):
            yield ref, book.page(ref)


def run_show(a) -> int:
    from ..detectors import EDGE_PUNCT
    from ..names import key_of
    book, refs = _pages(a)
    rows = []
    for ref, page in _built(book, refs, "building"):
        for i, b in enumerate(page["blocks"]):
            if not a.words:
                rows.append({"ref": ref, "block": i, "kind": b["kind"],
                             "runs_on": b["runs_on"],
                             "text": " ".join(w["text"] for w in b["words"])})
                continue
            rows += [{"ref": ref, "block": i, "text": w["text"],
                      "key": key_of(w["text"].strip(EDGE_PUNCT), a.root),
                      "at": " + ".join(":".join(str(x) for x in p[:2]) for p in w["at"]),
                      "join": w.get("join", ""), "printed": w.get("sic", "")}
                     for w in b["words"]]
    out(a, rows)
    return 0


def run_grep(a) -> int:
    from ..layout import repo_root, texts
    from ..search import grep
    roots = [a.root] if a.root else texts(repo_root())
    got = grep(roots, a.pattern, page_refs(a), a.case_sensitive, a.printed)
    # The scope whatever was found: only it tells "the book does not say this" from "the
    # pages searched do not".
    out(a, got["scope"], "scope", heading=True)
    if got["spelled"]:
        out(a, got["spelled"], "spelled", heading=True)
    out(a, got["matches"], "matches", heading=True)
    return 0


def run_check(a) -> int:
    from ..text import raw_lines, unaccounted
    book, refs = _pages(a)
    rows = []
    for ref, page in _built(book, refs, "checking"):
        nxt = book.next(ref)
        found = unaccounted(page, raw_lines(ref, a.root),
                            raw_lines(nxt, a.root) if nxt else None)
        rows += [{"ref": ref, "problem": m} for m in found]
        rows += [{"ref": ref, "problem": f"{q['line']}: not applied: {q['why']}"}
                 for q in page["refused"]]
    out(a, rows)
    print(f"{len(refs)} pages, {len(rows)} problems", file=sys.stderr)
    return 1 if rows else 0


def run_hyphens(a) -> int:
    from ..hyphens import unsettled
    from ..names import keyed
    _, refs = _pages(a)
    with progress("reading the books") as tick:
        rows = unsettled(a.root, refs, tick)
    out(a, [{**r, "write_as": keyed(r["word"], a.root)} for r in rows])
    print(f"{len(rows)} breaks unsettled", file=sys.stderr)
    return 0
