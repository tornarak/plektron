"""How far each book has got, a stage at a time and on whose word: what the front page shows.

**Nothing is counted here a second way.** A page's stage is `pipeline.survey`'s, an open
question `questions.ask`'s, a round `issue_rounds`' and an issue `issues`'. Every total is the
book's pages of text: no plate, blank, cover, map or leaf of apparatus.

**Each stage is its pages and who did it**, by rank. Of `ruled` the ranks are of marks (`@resp`),
since one page holds marks of every rank. Of `proofread` the pages are those agents' rounds have been
over, and the ranks are of issues filed: the editor's own reading leaves no record, and is never
complete as a stage is. Being scanned is no stage: a book here has been.

A count takes a minute for the longest book, so the front page of the live server shows the last
(`KEPT`) and has another made in a process of its own (`refresh`). `site build` counts afresh.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from . import issue_rounds, issues, layout, pipeline, provenance, rulings_db
from .atomic import write_atomic
from .questions import ask, pages
from .refs import ref_of_line

#: Where a book's last count is kept. Derived, and not in git.
KEPT = Path("mz/progress.json")
#: The questions that keep a page from being ruled. Not `no_entry`: a name without an entry is
#: no backlog. Nor `spelling`, which proofreading settles, nor `picture_text`.
OPEN = ("band", "page_join", "note_runover", "compound", "word", "hyphen", "which_entry")
#: The ranks, the nearest to the editor first.
RANKS = ("ed", "gt", "llm", "mz")
_RESP = re.compile(r'\bresp="([^"]*)"')
#: Seconds a kept count is good for on the live front page.
FRESH = 600
_counting: subprocess.Popen | None = None


def count(root: Path) -> dict:
    """`{pages, stages: [{name, done, by, of?}]}`: the pages a stage is done on, and `by`, how
    much each rank did, of pages or of what `of` names. None is what nobody here knows: no
    round on this machine (`done`), or no database (`by`)."""
    from .paths import all_leaves
    root = Path(root)
    rows = [r for r in pipeline.survey(all_leaves(root), root)
            if r["stage"] != pipeline.EXEMPT_STAGE]
    stages = [_stage(name, [r[column] for r in rows if r[column] in ("gt", "llm")])
              for name, column in (("zoned", "zones"), ("transcribed", "ocr"))]
    stages.append(_ruled(root, {r["ref"] for r in rows if r["built"] == "current"}))
    if any(r["english"] for r in rows):
        from .translation import RESP
        # A page with nothing to put into English has none to wait for.
        stages.append(_stage("translated", [RESP.lstrip("#") for r in rows if r["english"] == "done"
                                            or (r["built"] == "current" and not r["english"])]))
    stages.append(_proofread(root, {r["ref"] for r in rows}))
    return {"pages": len(rows), "stages": stages}


def _ranked(whose: Iterable[str]) -> dict[str, int]:
    n = Counter(whose)
    return {w: n[w] for w in RANKS if n[w]}


def _stage(name: str, whose: list[str]) -> dict:
    return {"name": name, "done": len(whose), "by": _ranked(whose)}


def _ruled(root: Path, built: set[str]) -> dict:
    if not built:
        return {"name": "ruled", "done": 0, "by": {}, "of": "marks"}
    waiting = {ref for rows in ask(root, pages(root), OPEN).values()
               for r in rows for ref in _stands_on(r)}
    marks = [x.lstrip("#") for ref in built for said in _RESP.findall(
                 (root / "tei" / f"{layout.stem_for(ref, root)}.xml").read_text(encoding="utf-8"))
             for x in said.split()]
    return {"name": "ruled", "done": len(built - waiting), "by": _ranked(marks), "of": "marks"}


def _stands_on(q: dict) -> set[str]:
    """Every page a question stands on. Its `ref` is only the first."""
    return {q["ref"], *q.get("refs", ()),
            *(ref_of_line(o["line"]) for o in q.get("occurrences", ()))}


def _proofread(root: Path, here: set[str]) -> dict:
    read: set[str] | None = None
    for id_ in issue_rounds.here(root):
        made = issue_rounds.load(root, id_)
        if made["what"] != "pages":
            continue
        read = read or set()
        for b in made["batches"]:
            if (issue_rounds.folder(root, id_) / "back" / b["id"]).exists():
                read |= here & set(b["asks"])
    filed = (None if rulings_db.token(root) is None else
             Counter("ed" if x["by"] == "ed" else "llm" for x in issues.load(root)))
    before = layout.issues_before(root)
    return {"name": "proofread", "done": None if read is None else len(read),
            "by": None if filed is None else {"ed": filed["ed"], "llm": filed["llm"]},
            "of": "issues", "before": before and before["n"]}


# --- as it is shown ----------------------------------------------------------------------

#: What each rank is, to somebody who has not met its name.
MEANS = {"ed": "by the editor",
         "gt": "checked by a person against the scan",
         "llm": "by a model", "mz": "by rule"}


def bar(stage: dict, total: int) -> list[dict]:
    """The parts of a stage's bar, `{rank, share, said}`: the ranks in the order of `RANKS`,
    together as long as the stage's pages and divided as what was done was, then `none`, the
    pages not done. `share` is a percent of the whole bar, `said` what the part is in words."""
    by = {w: n for w in RANKS if (n := (stage["by"] or {}).get(w))}
    if stage.get("before"):
        by = {"ed": by.pop("ed", 0) + stage["before"], **by}
    whole, done = sum(by.values()), stage["done"] or 0
    out = [{"rank": w, "share": round(100 * done / total * n / whole, 2),
            "said": _said(stage, w, n, whole)} for w, n in by.items()] if total and done else []
    if done < total:
        rest = f"{total - done:,} page{'' if total - done == 1 else 's'} not done"
        if stage["done"] is None:
            rest = ". ".join(["No agent has proofread it on record",
                              *(_said(stage, w, n, whole) for w, n in by.items())])
        out.append({"rank": "none", "share": round(100 * (total - done) / total, 2), "said": rest})
    return out


def _said(stage: dict, rank: str, n: int, whole: int) -> str:
    of = stage.get("of", "pages")
    what = of.removesuffix("s") if n == 1 and of != "marks" else of
    if of == "issues":
        out = f"{n:,} {what}, found {MEANS[rank]} (#{rank})"
        before = stage.get("before") if rank == "ed" else None
        return out + (f", at least {before:,} of them before there was a tracker" if before else "")
    return f"{n:,}{f' of {whole:,}' if of == 'marks' else ''} {what}, {MEANS[rank]} (#{rank})"


def title(stage: dict, total: int) -> str:
    """What is printed on the bar: `802/802 zoned`."""
    return (f"{stage['name']}: no round recorded" if stage["done"] is None else
            f"{stage['done']:,}/{total:,} {stage['name']}")


def label(stage: dict, total: int) -> str:
    """`title`, and how much each rank did: `802/802 zoned (1 #gt, 801 #llm)`."""
    out = title(stage, total)
    if not stage["by"]:
        return out
    who = [f"{n:,} #{w}" for w in RANKS if (n := stage["by"].get(w)) is not None]
    if stage.get("before"):
        who[0] += f" and at least {stage['before']:,} before the tracker"
    return f"{out} ({', '.join(who)}{' ' + stage['of'] if 'of' in stage else ''})"


# --- the last count ----------------------------------------------------------------------

def keep(root: Path, got: dict) -> None:
    by = provenance.encode(provenance.Producer(
        step="harness site progress", label="how far the book has got", kind="rule",
        version=provenance.SCHEMA))
    p = Path(root) / KEPT
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps({"by": by, "of": got}, ensure_ascii=False) + "\n")


def kept(root: Path) -> dict | None:
    """The last count, or None where there is none that can be read."""
    try:
        return json.loads((Path(root) / KEPT).read_text(encoding="utf-8"))["of"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def refresh(roots: Iterable[Path]) -> bool:
    """Have the books counted again where a last count is older than `FRESH`, and say whether
    that began. In a process of its own: a count holds the book still while it reads
    (`text.held`), and a server has saves to take."""
    global _counting
    if _counting is not None and _counting.poll() is None:
        return False
    roots = list(roots)
    if all((p := r / KEPT).is_file() and time.time() - p.stat().st_mtime < FRESH for r in roots):
        return False
    _counting = subprocess.Popen(
        [sys.executable, "-m", "harness", "site", "progress", *map(str, roots)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True
