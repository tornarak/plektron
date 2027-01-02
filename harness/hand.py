"""What `harness reading edit` shows and saves: a page whole, with whatever is still asked
about its lines (`doubts.asked`), read by an agent or by nobody.

It opens on what is known of the page: its text; else a reading nobody has accepted; else
the recognizer's draft. A line whose reading is saved is the editor's and no other line is,
as with `doubts.answer`; an answer about a misprint is a ruling, and leaves its line whose it
was. A page **finished** is the editor's whole and goes into `gt/ocr/`, checked text, where a
model's reading never goes.

On a page that is in no text yet, what is saved waits in `review/PP-NNN/decision.json`, the
answers about misprints too, since a ruling names a line of the text.
"""
from __future__ import annotations

import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

from . import judgements, keying, names
from .accept import _lay
from .doubts import _nfd, answer, asked, dismiss, put_aside, rule
from .fixes import freeze
from .proposal_check import _said, _value
from .readings import GT_RANK, GT_STORE, text_source
from .refs import DISCARD_ZONES, norm_ref
from .review import load_decisions, load_proposal, save_decisions

DRAFT = "mz/ocr"
#: What `_strange` found when it first looked at each book.
_LOOKED: dict[tuple, Any] = {}
#: Yes and no to a misprint, each `printed => …` as `doubts.rule` takes it.
RULED = ("misprint", "meant")
MISPRINTS = ("native misprint", "misprint")


def _answered(asks: list[dict], held: dict[str, str],
              ruled: dict[str, str] | None = None) -> list[dict]:
    """A line's open questions, each with what has been `said` of it: the answers about
    misprints that wait with the line, and as a question of its own each one the editor
    found, or has `ruled` on."""
    said = {form: ("misprint", given) for form, given in (ruled or {}).items()}
    said |= {form: (k, given) for k in RULED
             for form, given in judgements.parse(held[k]).items()}
    out = []
    for q in asks:
        k, given = said.pop(q["form"], ("", "")) if q["ask"] in MISPRINTS else ("", "")
        out.append(q | {"said": k or ("unsure" if q["unsure"] else "")}
                   | ({"other": given} if k == "misprint" else {}))
    return out + [{"ask": "misprint", "form": form, "second": "", "why": "", "to": "",
                   "other": given if k == "misprint" else "", "said": k}
                  for form, (k, given) in said.items()]


def page(ref: str, root: Path = Path(".")) -> dict:
    """`{ref, store, read, checked, lines}`: where the page's words come from, whether they
    are a reading nobody has accepted, whether they are checked text, and every line that is
    transcribed, down the page. A line that `waits` is in no text until the page is
    finished; `misprint` and `meant` are the answers waiting with it. `asks` is what is open
    on it, each with what has been `said`, and each misprint the editor has ruled on;
    checked text asks nothing."""
    from . import rulings_db as db
    from .lines import alto_for_lines, page_lines
    from .paths import proposal_path
    ref, root = norm_ref(ref), Path(root)
    path, rank = text_source(ref, root)
    there = path.exists()
    final = there and rank == GT_RANK
    alto = path if there else alto_for_lines(ref, root, DRAFT)
    if not alto.exists():
        raise ValueError(f"{ref} has no lines to read yet: `harness lines predict {ref}` "
                         "finds them")
    said, out = load_decisions(ref, root), []
    asks: dict[int, list[dict]] = {}
    for q in () if final else asked(ref, root):
        asks.setdefault(int(q["line"]), []).append(q)
    ruled: dict[str, dict[str, str]] = {}
    for r in db.stored(root, "misprint") if there else ():
        if r["review"] == "ed":
            ruled.setdefault(r["line"], {})[r["printed"]] = r["corrected"]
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
                    **(held := {k: mine.get(k, "") if waits else "" for k in RULED}),
                    "asks": _answered(asks.get(i, []), held, ruled.get(r["line_id"]))})
    return {"ref": ref, "store": str(path.parent.relative_to(root)) if there else DRAFT,
            "read": bool(read), "checked": final, "lines": out}


def pages(root: Path = Path(".")) -> list[str]:
    """Every page of the book that has lines to read."""
    from .paths import all_refs
    from .readings import text_refs
    from .zones import LEAF_KINDS, load_splits
    kinds = load_splits(root)
    return sorted(r for r in {*text_refs(root), *all_refs(root, DRAFT)}
                  if kinds.get(r) not in LEAF_KINDS)


def unchecked(root: Path = Path(".")) -> list[str]:
    """Those of `pages` that are not checked text yet."""
    from .paths import all_refs
    done = set(all_refs(root, GT_STORE))
    return [r for r in pages(root) if r not in done]


def questions(refs: list[str], root: Path = Path(".")) -> dict[str, dict[str, int]]:
    """How many questions of each kind are open on each page: those of `refs`, or every page
    whose text is a model's. One put aside is not counted, and a page with none is left out."""
    from .readings import GT_RANK, text_refs, text_source
    out = {}
    for ref in refs or text_refs(root):
        if text_source(ref, root)[1] != GT_RANK and (
                got := [q for q in asked(ref, root) if not q["unsure"]]):
            out[ref] = dict(Counter(q["ask"] for q in got))
    return out


def after(ref: str, queue: list[str], root: Path = Path(".")) -> str:
    """The page to go to from a finished one: the next not yet checked, of `queue` or of the
    book, and round to its start; or `""`."""
    left = [r for r in unchecked(root) if r != ref and (not queue or r in queue)]
    return next((r for r in left if r > ref), left[0] if left else "")


def _read(ref: str, edits: list[dict], lines: dict[int, dict], root: Path) -> dict[int, str]:
    """What the edits say each line reads, for those that say. Raises on the first that may
    not be written."""
    from .detectors import unlicensed_marks
    rules, out = keying.rules(root), {}
    for e in edits:
        i, given = int(e["index"]), e.get("text")
        if i not in lines:
            raise ValueError(f"{ref} has no line {i}. Nothing was written")
        if lines[i]["text"] != _nfd(e.get("prior", "")):
            raise ValueError(f"{ref}:{i} changed under this page since it was opened: it now "
                             f"says {lines[i]['text']!r}. Nothing was written: reload, and "
                             "do this line again")
        for k in RULED:
            _said(e.get(k) or "", "as_printed" if k == "meant" else k, root)
        if gone := e.get("dismiss"):
            if not any(q["ask"] in MISPRINTS and q["form"] == _nfd(gone)
                       for q in lines[i]["asks"]) and not dismiss(
                           ref, i, root, gone)[0]["withdrawn"]:
                raise ValueError(f"{ref}:{i} has no misprint {gone!r} to dismiss. Nothing was "
                                 "written")
            continue
        if aside := e.get("unsure"):
            if not any(q["form"] == _nfd(aside) for q in lines[i]["asks"]):
                raise ValueError(f"{ref}:{i}: nothing is asked about {aside!r}. Nothing was "
                                 "written")
            continue
        if given is None and not e.get("note") and not lines[i]["waits"]:
            continue
        if given is None and lines[i]["waits"] and any(
                q["ask"] not in MISPRINTS for q in lines[i]["asks"]):
            raise ValueError(f"{ref}:{i}: say how the line reads first: until its page is in "
                             "the text the two answers are kept as one. Nothing was written")
        text = lines[i]["text"]
        if given is not None and _nfd(given) != text:
            text = rules.fold(_nfd(_value(re.sub(r"\s*\n\s*", " ", given), "text", root)[0]))
        if not text.strip():
            raise ValueError(f"{ref}:{i} is empty. Nothing was written. A mark that is not "
                             f"print is ruled out with `harness lines omit {ref}`")
        if bad := unlicensed_marks(text, rules):
            raise ValueError(f"{ref}:{i}: unlicensed mark: " + "; ".join(
                f"{h['mark']} on {h['base']} in {h['context']!r}" for h in bad)
                + ". Nothing was written")
        out[i] = text
    return out


def _dismiss(ref: str, edits: list[dict], lines: dict[int, dict], held: dict[int, dict],
             root: Path) -> None:
    """Take these misprints away, and out of the answers waiting with their lines (`held`,
    and `lines`, which finishing reads)."""
    for e in edits:
        i, form = int(e["index"]), _nfd(e["dismiss"])
        dismiss(ref, i, root, form, commit=True)
        for k in RULED if lines[i]["waits"] else ():
            left = {p: c for p, c in judgements.parse(lines[i][k]).items() if p != form}
            lines[i][k] = " | ".join(f"{p} => {c}" for p, c in left.items())
            if i in held:
                held[i][k] = lines[i][k]
    if any(int(e["index"]) in held and lines[int(e["index"])]["waits"] for e in edits):
        save_decisions(ref, held, root, stamp=time.strftime("%Y-%m-%dT%H:%M:%S%z"))


def _strange(typed: str, was: str, root: Path) -> list[str]:
    """`names.strange`, by the book's words as they were when the screen was first used:
    gathering them again after every line would hold up the next one for seconds."""
    with names.one_look(_LOOKED):
        return names.strange(typed, _nfd(typed), was, root, keys=False)


def save(ref: str, edits: list[dict], root: Path = Path("."), finish: bool = False) -> dict:
    """Take what the editor says of these lines, `{index, prior, text, note, misprint, meant}`
    each, all or none. One with no `text` says nothing of how its line reads. One with
    `dismiss` takes that misprint away and says nothing else (`doubts.dismiss`); beside another
    that says how the line reads, it was a misreading. One with `unsure` puts the question
    about that form aside (`doubts.put_aside`). With
    `finish`, every other line is taken as it stands and the page becomes checked text.

    `{ref, lines, texts, changed, finished, refused, moved}`: `texts` is each line given one
    as it was kept, a `{key}` written out; `refused` names each answer about a misprint that
    could not go in, whose line is saved all the same; `moved` says a line has a new index,
    so a page opened before this names the wrong ones; `strange`, what looks a slip in what
    was typed, which went in all the same (`names.strange`)."""
    from . import rulings_db as db
    was = page(ref, root)
    ref, root, lines = was["ref"], Path(root), {x["index"]: x for x in was["lines"]}
    texts = _read(ref, edits, lines, root)
    # Before anything is written, or a slip would be a word of the book.
    odd = {i: _strange(t, lines[i]["text"], root) for i, t in sorted(texts.items())
           if t != lines[i]["text"]}
    freeze(ref, root)
    # Not stripped: `form => ` is one meant as printed for no reason given.
    said = {int(e["index"]): {k: e.get(k) or "" for k in ("note", *RULED)}
            for e in edits if not e.get("dismiss") and not e.get("unsure")}
    finish = finish and not was["checked"]
    held = {i: dict(v) for i, v in load_decisions(ref, root).items()}
    with db.one_save(root) as press:
        _dismiss(ref, [e for e in edits if e.get("dismiss")], lines, held, root)
        for e in edits:
            if e.get("unsure"):
                put_aside(ref, int(e["index"]), root, e["unsure"])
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
                       **(said.get(i) or {k: lines[i][k] for k in ("note", *RULED)})}
        if waiting:
            save_decisions(ref, held, root, stamp=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        for i in sorted(set(texts_in) - waiting):
            answer(ref, i, root, texts_in[i], said[i]["note"], commit=True)
        if finish:
            _lay(ref, root, was["store"], commit=True, to=GT_STORE, texts=whole)
            press.wrote(text_source(ref, root)[0])
        at = {x["line_id"]: x["index"] for x in page(ref, root)["lines"]}
        now = {i: at[x["line_id"]] for i, x in lines.items()}
        refused, strange = [], [{"line": now[i], "why": w} for i, why in odd.items() for w in why]
        for i, x in sorted((held if finish else said).items()):
            for k in RULED if finish or i not in waiting else ():
                for printed, given in judgements.parse(x.get(k) or "").items():
                    # `as_printed` wants to know how: where nothing was typed, they looked.
                    pair = f"{printed} => {given or 'the editor, at the scan'}"
                    try:
                        rule(ref, now[i], root, pair, meant=k == "meant", commit=True)
                        if k == "misprint":
                            strange += [{"line": now[i], "why": w}
                                        for w in _strange(given, lines[i]["text"], root)]
                    except ValueError as e:
                        refused.append({"line": now[i], "said": pair, "why": str(e)})
    return {"ref": ref, "lines": len(texts_in), "texts": texts, "finished": finish,
            "refused": refused, "strange": strange,
            "moved": any(i != n for i, n in now.items()),
            "changed": sorted(i for i in texts if texts[i] != lines[i]["text"])}
