"""Pages read twice: a random share of a model-read book, read again by a reader who sees
nothing of the first reading, to measure how often a reading is wrong.

**It stops nothing.** The first reading is the page's, and stays so; the lines where the two
differ are the editor's to settle (`doubts`), and the error rate is what their answers show.
A mistake both readers make is not seen, so the rate is a floor.

Which pages is `readings.draw`'s: fixed by the page's name, so nobody can draw again. How
many is the book's (`read_twice` in its manifest).

**The second reader works in a copy of the book** (`lay`): links to everything the book
has, but for the pages drawn, whose readings, text and rulings are left out. Every command
takes a root and works there as it does here.

**A third reading** is asked for, never drawn: every page read twice, in the same kind of
copy. It is set beside the text as the editor left it, and not beside the first reading, so
what the second round settled is not asked again.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import shutil
import unicodedata
from pathlib import Path

from .layout import read_twice, stem_for, workspace_root
from .paths import all_refs, proposal_path, review_dir
from .readings import GT_STORE, LLM_STORE, draw
from .refs import norm_ref

#: Under `review/PP-NNN/`: the second reading, a proposal like the first.
SECOND = "second.json"
#: Each later reading by its number.
NTH = {2: SECOND, 3: "third.json"}
#: At the copy's top: which reading it is for, and its pages, each with a digest of its first.
PAGES = "pages.json"
#: What of a drawn page's `review/` directory is no part of its reading.
_BEFORE = ("leaf.json", "leaf_second.json", "leaf_answers.json", "zones.json",
           "zones_second.json", "zones_answers.json",
           "lines.json")


def drawn(root: Path, nth: int = 2) -> list[str]:
    """The pages to be read twice, of those a reading is the text of; or, for a third
    reading, those of them read twice."""
    share, held = read_twice(root), set(all_refs(root, GT_STORE))
    pages = [r for r in all_refs(root, LLM_STORE) if r not in held]
    if nth > 2:
        return [r for r in pages if nth_path(r, root, nth - 1).exists()]
    return [r for r in pages if draw(r, "read twice", root) < share]


def nth_path(ref: str, root: Path, nth: int = 2) -> Path:
    return review_dir(ref, root) / NTH[nth]


def copy_of(root: Path, what: str = "pages") -> Path:
    """Where the second readers' copy of this book is laid out: one a book, so that the
    books of a workspace are out at once, and one for leaves (`leaves_twice`) beside it."""
    ws, book = workspace_root(root), Path(root).resolve()
    if not ws:
        return book.parent / "scratch" / what / book.name
    ws = ws.resolve()
    return ws.parent / "scratch" / what / book.name / ws.name / book.name


def top_of(copy: Path, root: Path) -> Path:
    return copy.parent if workspace_root(root) else copy


def _texts(path: Path) -> dict[int, str]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {int(i): unicodedata.normalize("NFD", r.get("text") or "")
            for i, r in doc["lines"].items()}


def _digest(ref: str, root: Path) -> str:
    return hashlib.sha256(json.dumps(sorted(_texts(proposal_path(ref, root)).items()))
                          .encode()).hexdigest()


def link(src: Path, dst: Path, skip=lambda name: False) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    for p in src.iterdir() if src.is_dir() else ():
        if not skip(p.name):
            (dst / p.name).symlink_to(p.resolve())


def lay(refs: list[str], root: Path, nth: int = 2) -> Path:
    """Lay out the copy for these pages, and return its root. What the first reading of
    them left anywhere is not in it."""
    from . import rulings_db as db
    root, out, copy = Path(root), set(refs), copy_of(root)
    top, ws = top_of(copy, root), workspace_root(root)
    if top.exists():
        raise ValueError(f"{top} is laid out already")
    if ws:
        link(ws, top, lambda n: n in (root.resolve().name, db.DIR))
    link(root, copy, lambda n: n in ("review", "llm", "mz", "tei", db.DIR))
    # The names of the book's words, gathered from its text: the copy's text is another.
    link(root / "mz", copy / "mz", lambda n: n.endswith(".json"))
    link(root / "llm", copy / "llm", lambda n: n == "ocr")
    hidden = {f"{stem_for(r, root)}.xml" for r in out}
    link(root / LLM_STORE, copy / LLM_STORE, hidden.__contains__)
    link(root / "tei", copy / "tei", hidden.__contains__)
    link(root / "review", copy / "review", lambda n: n in out or n.startswith("_"))
    for r in refs:
        link(review_dir(r, root), review_dir(r, copy), lambda n: n not in _BEFORE)
    if db.exists(root):
        db.copy_without(root, copy, out)
    (copy / PAGES).write_text(json.dumps(
        {"nth": nth, "pages": {r: _digest(r, root) for r in refs}}, indent=1), encoding="utf-8")
    return copy


def _laid(root: Path) -> dict:
    p = copy_of(root) / PAGES
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"nth": 0, "pages": {}}


def laid(root: Path, nth: int = 2) -> list[str]:
    """The pages the copy was laid out for, if there is one for this reading."""
    have = _laid(root)
    return sorted(have["pages"]) if have["nth"] == nth else []


def take(root: Path, store: str = "mz/ocr") -> list[dict]:
    """Bring each finished reading home, whichever the copy is for: `{ref, state, why}`,
    `state` `read twice` or `being read`. The copy goes once every page of it is in."""
    from .accept import accept
    copy, have, out = copy_of(root), _laid(root), []
    for ref in sorted(have["pages"]):
        why, home = "", nth_path(ref, root, have["nth"])
        if not home.exists():
            if have["pages"][ref] != _digest(ref, root):
                raise ValueError(
                    f"{ref}: its first reading has changed since the copy was laid out, so the "
                    f"two may not be two readings. If a later reader wrote to {root} and "
                    f"not to {copy}, put review/{ref}/proposal.json back from git")
            try:
                accept(ref, copy, store)
                shutil.copyfile(proposal_path(ref, copy), home)
            except ValueError as e:
                why = str(e)
        out.append({"ref": ref, "state": "being read" if why else "read twice", "why": why})
    if out and not any(r["why"] for r in out):
        top = top_of(copy, root)
        shutil.rmtree(top)                          # links and all; nothing they point at
        if workspace_root(root):
            top.parent.rmdir()
    return out


def _said(ref: str, root: Path) -> dict[int, str]:
    """The editor's answers on the page, by line."""
    from .review import load_decisions
    return {i: unicodedata.normalize("NFD", v["text"])
            for i, v in load_decisions(ref, root).items()}


def differ(ref: str, root: Path, nth: int = 2) -> list[dict]:
    """The lines two readers read differently: `{line, first, second, to}`, the words that
    differ and the later one's whole line. Nothing for a page not read again. A third
    reading's `first` is the text with the editor's answers in it."""
    if not nth_path(ref, root, nth).exists():
        return []
    a, b = _texts(proposal_path(ref, root)), _texts(nth_path(ref, root, nth))
    if nth > 2:
        a |= _said(ref, root)
    out = []
    for i in sorted({*a, *b}):
        x, y = a.get(i, "").split(), b.get(i, "").split()
        runs = [(x[i1:i2], y[j1:j2]) for tag, i1, i2, j1, j2
                in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes()
                if tag != "equal"]
        if runs:
            first, second = (" … ".join(" ".join(r[n]) or "(nothing)" for r in runs)
                             for n in (0, 1))
            out.append({"line": i, "first": first, "second": second, "to": b.get(i, "")})
    return out


def _wrong(said: str, truth: str) -> int:
    """Characters to change to make one the other."""
    return sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
        None, said, truth, autojunk=False).get_opcodes() if tag != "equal")


def measure(ref: str, root: Path, nth: int = 2) -> dict:
    """One page read again: its lines and letters, how many lines `differ`, how many of
    those are still `open`, and what the editor's answers found wrong in the first reading."""
    first, said = _texts(proposal_path(ref, root)), _said(ref, root)
    apart = {d["line"] for d in differ(ref, root, nth)}
    wrong = {i: _wrong(first.get(i, ""), t) for i, t in said.items() if t != first.get(i, "")}
    return {"ref": norm_ref(ref), "lines": sum(1 for t in first.values() if t),
            "letters": sum(map(len, first.values())), "differ": len(apart),
            "open": len(apart - set(said)), "lines_wrong": len(wrong),
            "letters_wrong": sum(wrong.values())}
