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
    p = action(g, "check", run_check,
               help="the gate: puts each page's words back and compares them with "
               "its lines. Exit 1 on a character unaccounted for or a correction "
               "that could not be applied. Writes nothing")
    refs_arg(p, all_="every page with a text")
    p = action(g, "hyphens", run_hyphens,
               help="the words a line end broke whose hyphen nothing has settled, each "
               "with how the project's books print its two halves elsewhere: the "
               "evidence for a row in rulings/hyphens.md. Writes nothing")
    refs_arg(p, all_="every page with a text")
    p = action(g, "expand", run_expand,
               help="turn the names in a file edited by hand into the forms they name: "
               "`{key}`, `{chukchi:key}`, `{=…}` (`harness/names.py`). For an article, an "
               "annotation, a lexicon note and the ruling tables no command writes. "
               "Lists each name with its line. Exit 1 if anything is refused, and that "
               "file is not written. A typed form passes only where a book prints "
               "exactly it, or the file's last commit has it. Report by default")
    arg(p, "files", nargs=-1, required=True, metavar="FILE...")
    opt(p, "--commit", is_flag=True, help="write the files; report otherwise")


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
    _, refs = _pages(a)
    with progress("reading the books") as tick:
        rows = unsettled(a.root, refs, tick)
    out(a, rows)
    print(f"{len(rows)} breaks unsettled", file=sys.stderr)
    return 0


def _last_commit(path) -> str:
    """The file as git last had it, `""` where git has none."""
    import subprocess
    got = subprocess.run(["git", "show", f"HEAD:./{path.name}"], cwd=path.parent,
                         capture_output=True, text=True, encoding="utf-8", check=False)
    return got.stdout if got.returncode == 0 else ""


def _let_in(path, add: list[str] | None = None) -> str:
    """The names from elsewhere this command has written in `path`: on the page they look
    typed, and no commit may hold them yet. Kept inside `.git`, so never in a commit and
    never the edition's. `add` puts more there."""
    import json
    import subprocess
    from pathlib import Path

    from ..atomic import write_atomic
    got = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=path.parent,
                         capture_output=True, text=True, encoding="utf-8", check=False)
    if got.returncode != 0:
        return ""
    store = Path(got.stdout.strip()) / "harness-expanded.json"
    try:
        kept = json.loads(store.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        kept = {}
    if add:
        kept[str(path)] = sorted({*kept.get(str(path), []), *add})
        write_atomic(store, json.dumps(kept, ensure_ascii=False, indent=1) + "\n")
    return "\n".join(kept.get(str(path), []))


def run_expand(a) -> int:
    from pathlib import Path

    from ..atomic import write_atomic
    from ..names import expand
    from ..text import held
    paths = [Path(f).resolve() for f in a.files]
    if bad := [p for p in paths if p.suffix == ".json"]:
        raise ValueError(f"{bad[0]}: a JSON store has a command that writes it")
    named, unprinted, refused = [], [], []
    with held():
        for p in paths:
            text, wrong = p.read_text(encoding="utf-8"), False
            was, foreign = _last_commit(p) + "\n" + _let_in(p), []
            lines = text.split("\n")
            for i, line in enumerate(lines):
                e = expand(line, a.root, allowed=was, in_place=True)
                at = {"file": p.name, "line": i + 1}
                named += [{**at, "name": n, "form": f} for n, f in e.named]
                unprinted += [{**at, "form": f} for f in e.unprinted]
                foreign += e.unprinted
                refused += [{**at, "why": w} for w in e.refused]
                wrong = wrong or bool(e.refused)
                if e.named or e.unprinted:
                    lines[i] = e.text
            if a.commit and not wrong and (new := "\n".join(lines)) != text:
                write_atomic(p, new)
                if foreign:
                    _let_in(p, foreign)
    out(a, named, name="named")
    if unprinted:
        out(a, unprinted, name="unprinted", heading=True)
    if refused:
        out(a, refused, name="refused", heading=True)
    return 1 if refused else 0
