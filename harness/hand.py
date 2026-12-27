"""A page read by hand, whole: `harness reading edit`, with no agent before it or after.

It opens on what is known of the page: its text; else a reading nobody has accepted; else
the recognizer's draft. A line saved is the editor's and no other line is, as with
`doubts.answer`. A page **finished** is the editor's whole and goes into `gt/ocr/`, checked
text, where a model's reading never goes.

On a page that is in no text yet, what is saved waits in `review/PP-NNN/decision.json`, a
misprint too, since a ruling names a line of the text.
"""
from __future__ import annotations

import time
from pathlib import Path

from . import keying
from .accept import _lay
from .doubts import _nfd, answer, rule
from .proposal_check import _said
from .readings import GT_RANK, GT_STORE, text_source
from .refs import DISCARD_ZONES, norm_ref
from .review import load_decisions, load_proposal, save_decisions

DRAFT = "mz/ocr"


def page(ref: str, root: Path = Path(".")) -> dict:
    """`{ref, store, read, checked, lines}`: where the page's words come from, whether they
    are a reading nobody has accepted, whether they are checked text, and every line that is
    transcribed, down the page. A line that `waits` is
    in no text until the page is finished; `misprint` is one waiting with it."""
    from .lines import alto_for_lines, page_lines
    from .paths import proposal_path
    ref, root = norm_ref(ref), Path(root)
    path, rank = text_source(ref, root)
    there = path.exists()
    final = there and rank == GT_RANK
    alto = path if there else alto_for_lines(ref, root, DRAFT)
    if not alto.exists():
        raise ValueError(f"{ref} has no lines to read yet: `harness ocr predict {ref}` "
                         "finds them")
    said, out = load_decisions(ref, root), []
    read = {} if there or not proposal_path(ref, root).exists() else load_proposal(ref, root)
    for r in sorted(page_lines(alto, root, ref=ref), key=lambda r: r["y_rank"]):
        if r["zone"] in DISCARD_ZONES:
            continue
        i, mine = r["index"], said.get(r["index"]) or {}
        # Boxed after an unchecked page went in, a line is in no text until it is finished.
        waits = not there or (r["src"] == "corr" and not final)
        text = (mine or read.get(i) or r).get("text", r["text"]) if waits else r["text"]
        out.append({"index": i, "line_id": r["line_id"], "text": _nfd(text), "waits": waits,
                    "yours": final or bool(mine), "note": mine.get("note", ""),
                    "misprint": mine.get("misprint", "") if waits else ""})
    return {"ref": ref, "store": str(path.parent.relative_to(root)) if there else DRAFT,
            "read": bool(read), "checked": final, "lines": out}


def _read(ref: str, edits: list[dict], lines: dict[int, dict], root: Path) -> dict[int, str]:
    """What the edits say each line reads. Raises on the first that may not be written."""
    from .detectors import unlicensed_marks
    rules, out = keying.rules(root), {}
    for e in edits:
        i, text = int(e["index"]), _nfd(e["text"])
        if i not in lines:
            raise ValueError(f"{ref} has no line {i}. Nothing was written")
        if lines[i]["text"] != _nfd(e.get("prior", "")):
            raise ValueError(f"{ref}:{i} changed under this page since it was opened: it now "
                             f"says {lines[i]['text']!r}. Nothing was written: reload, and "
                             "do this line again")
        if not text.strip():
            raise ValueError(f"{ref}:{i} is empty. Nothing was written. A mark that is not "
                             f"print is ruled out with `harness reading omit {ref}`")
        if bad := unlicensed_marks(text, rules):
            raise ValueError(f"{ref}:{i}: unlicensed mark: " + "; ".join(
                f"{h['mark']} on {h['base']} in {h['context']!r}" for h in bad)
                + ". Nothing was written")
        if e.get("misprint"):
            _said(e["misprint"], "misprint", root)
        out[i] = text
    return out


def save(ref: str, edits: list[dict], root: Path = Path("."), finish: bool = False) -> dict:
    """Take the lines the editor answers for, `{index, text, prior, note, misprint}` each,
    all or none. With `finish`, every other line is taken as it stands and the page becomes
    checked text.

    `{ref, lines, changed, finished, refused, moved}`: `refused` names each misprint that
    could not go in, whose line is saved all the same; `moved` says a line has a new index,
    so a page opened before this names the wrong ones."""
    was = page(ref, root)
    ref, root, lines = was["ref"], Path(root), {x["index"]: x for x in was["lines"]}
    texts = _read(ref, edits, lines, root)
    said = {int(e["index"]): {k: (e.get(k) or "").strip() for k in ("note", "misprint")}
            for e in edits}
    finish = finish and not was["checked"]
    held = {i: dict(v) for i, v in load_decisions(ref, root).items()}
    if finish:
        whole = {i: texts.get(i, x["text"]) for i, x in lines.items()}
        # Every check of the page, before anything of it is written.
        _lay(ref, root, was["store"], commit=False, to=GT_STORE, texts=whole)
        texts_in = whole
    else:
        texts_in = texts
    waiting = {i for i in texts_in if finish or lines[i]["waits"]}
    for i in waiting:
        held[i] = {"text": texts_in[i],
                   **(said.get(i) or {k: lines[i][k] for k in ("note", "misprint")})}
    if waiting:
        save_decisions(ref, held, root, stamp=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    for i in sorted(set(texts_in) - waiting):
        answer(ref, i, root, texts_in[i], said[i]["note"], commit=True)
    if finish:
        _lay(ref, root, was["store"], commit=True, to=GT_STORE, texts=whole)
    at = {x["line_id"]: x["index"] for x in page(ref, root)["lines"]}
    now = {i: at[x["line_id"]] for i, x in lines.items()}
    refused = []
    for i, x in sorted((held if finish else said).items()):
        if x.get("misprint") and (finish or i not in waiting):
            try:
                rule(ref, now[i], root, x["misprint"], meant=False, commit=True)
            except ValueError as e:
                refused.append({"line": now[i], "misprint": x["misprint"], "why": str(e)})
    return {"ref": ref, "lines": len(texts_in), "finished": finish, "refused": refused,
            "moved": any(i != n for i, n in now.items()),
            "changed": sorted(i for i in texts if texts[i] != lines[i]["text"])}
