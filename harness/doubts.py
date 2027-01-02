"""What is still asked of the editor about a reading, and the editor's answer.

A reader's `doubt` and `as_printed` go to a second reader first, who is told nothing
(`reading blind`): where the two agree there is nothing to ask. The editor gets what is
left, every line of a page read twice that was read two ways (`twice`), and every
`misprint`, since only they approve one.

**An answer is kept on its line** (`review/PP-NNN/decision.json`) and written into the
page's text, whichever store holds it; the line is then the editor's, and no other line of
the page is (`readings.checked`). It is also how a line of a finished page is corrected.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from . import keying, names
from .judgements import is_native, keeps_a_mark, whole_word
from .paths import proposal_path
from .proposal_check import _said, _value
from .readings import text_source
from .refs import norm_ref
from .review import load_decisions, load_proposal, save_decisions
from .strips import kept
from .twice import NTH, differ

#: What is asked, most pressing first. `native misprint` holds the print until answered.
ASKS = ("letters", "read twice", "native misprint", "misprint")


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def unread(ref: str, root: Path = Path(".")) -> list[dict]:
    """The words of the page a second reader has not looked at (`strips.kept`)."""
    done = {str(i) for i in load_decisions(ref, root)}
    return [w for w in kept(ref, root) if w["agrees"] is None and w["line"] not in done]


def asked(ref: str, root: Path = Path(".")) -> list[dict]:
    """The page's open questions: `{ref, line, ask, form, second, other, why, text}`, and
    `to`, the whole line as the second reader has it; `unsure`, that the editor looked and
    could not tell (`put_aside`), those last."""
    ref = norm_ref(ref)
    if not proposal_path(ref, root).exists():
        return []                       # read by hand: nobody else is asking
    done, lines = load_decisions(ref, root), load_proposal(ref, root)
    out = []

    def ask(kind: str, line: int, form: str, **more) -> None:
        out.append({"ref": ref, "line": str(line), "ask": kind, "form": form, "second": "",
                    "other": "", "why": "", "to": "", "text": lines[line].get("text", ""),
                    "unsure": form in (lines[line].get("unsure") or ()), **more})
    for w in kept(ref, root):
        i = int(w["line"])
        if w["agrees"] is False and i not in done:
            ask("letters", i, w["form"], second=w["second"], why=w["why"],
                to=as_second(lines[i].get("text", ""), w["form"], w["second"]))
    again = {(d["line"], d["to"]): d for nth in NTH for d in differ(ref, root, nth)}
    for d in again.values():
        if d["line"] not in done and d["line"] in lines:
            ask("read twice", d["line"], d["first"], second=d["second"], to=d["to"])
    ruled = _ruled(ref, root)
    for i, rec in lines.items():
        for said in (rec.get("misprint") or {}).items():
            printed, corrected = whole_word(*said, rec.get("text") or "")
            if (i, printed) not in ruled:
                native = is_native(printed, rec, root)
                ask("native misprint" if native else "misprint", i, printed, other=corrected)
    return sorted(out, key=lambda q: (q["unsure"], ASKS.index(q["ask"]), int(q["line"])))


def put_aside(ref: str, line: int, root: Path, form: str) -> None:
    """The editor cannot tell: the question about this form stays open and is listed by
    itself, and the screen asks it no more. Kept on the reader's line, beside what it asks."""
    import json

    from .proposal_check import _write_json
    ref, form = norm_ref(ref), _nfd(form)
    if not any(q["line"] == str(line) and q["form"] == form for q in asked(ref, root)):
        raise ValueError(f"{ref}:{line}: nothing is asked about {form!r}. Nothing was written")
    path = proposal_path(ref, root)
    src = path.read_text(encoding="utf-8")
    read = json.loads(src)
    mine = read["lines"][str(line)]
    was = mine.get("unsure") or []
    if form not in was:
        mine["unsure"] = [*was, form]
        _write_json(path, read, src, {"by": "put aside by the editor", "field": "unsure",
                                      "edits": [{"line": str(line), "from": was,
                                                 "to": mine["unsure"]}]})


def as_second(text: str, form: str, read: str) -> str:
    """The line with what a second reader read in place of the words the first was unsure of.
    The marks round a word stay as they are, unless it is a mark that was asked about."""
    from .detectors import EDGE_PUNCT
    from .strips import printed
    text, read = _nfd(text), _nfd(read).split()
    words = list(re.finditer(r"\S+", text))
    at, form = printed(text, form)
    if at < 0 or not read or len(read) > len(words):
        return text
    first = next(n for n, w in enumerate(words) if w.end() > at)
    last = next(n for n, w in enumerate(words) if w.end() >= at + len(form))

    def like(n: int) -> float:
        return SequenceMatcher(None, " ".join(w.group() for w in words[n:n + len(read)]),
                               " ".join(read), autojunk=False).ratio()
    # Every run of as many words as were read that takes in, or lies in, those asked about.
    starts = range(max(0, min(first, last + 1 - len(read))),
                   min(len(words) - len(read), max(first, last + 1 - len(read))) + 1)
    n = max(starts, key=like)
    out, marks = text, form[-1:] in EDGE_PUNCT
    for w, said in reversed(list(zip(words[n:n + len(read)], read, strict=True))):
        old, core = w.group(), said.strip(EDGE_PUNCT)
        if not marks and core and (stem := old.strip(EDGE_PUNCT)):
            said = old.replace(stem, core, 1)
        out = out[:w.start()] + said + out[w.end():]
    return out


def _ruled(ref: str, root: Path) -> set[tuple[int, str]]:
    """The strings of the page the editor has ruled on: a misprint, or meant so."""
    from .rulings_db import stored
    ids = {r["line_id"]: i for i, r in _lines(ref, root).items()}
    return {(ids[r["line"]], r[c]) for t, c in (("misprint", "printed"), ("as_printed", "form"))
            for r in stored(root, t) if r["review"] == "ed" and r["line"] in ids}


def _lines(ref: str, root: Path) -> dict[int, dict]:
    from .lines import page_lines
    path = text_source(ref, root)[0]
    return {r["index"]: r for r in page_lines(path, root, ref=ref)} if path.exists() else {}


def page_line(ref: str, line: int, root: Path) -> dict:
    have = _lines(ref, root)
    if not have:
        raise ValueError(f"{ref}: the page is in no text yet: `harness reading accept {ref}` "
                         "first")
    if line not in have:
        raise ValueError(f"{ref} has no line {line}: it holds {min(have)}–{max(have)}")
    return have[line]


def _place(ref: str, rec: dict, text: str, root: Path, path: Path) -> int:
    """Set a line boxed since (`lines add`) into the finished page's file, where it is
    read, and return its index there. Every key moves with its line."""
    from lxml import etree

    from . import fixes
    from .line_order import lay_out, rekey, write_tree
    from .lines import page_lines
    recs = page_lines(path, root, ref=ref)
    old = [r["line_id"] for r in sorted(recs, key=lambda r: r["index"])]
    laid = [r for r in recs if r["src"] != "corr" or r["line_id"] == rec["line_id"]]
    tree = etree.parse(str(path))
    new = lay_out(tree, laid, {rec["line_id"]: text})
    write_tree(tree, path)
    # Boxes nobody has answered for stay staged, after the file's own lines.
    rekey(ref, root, old, new + [i for i in old if i not in new], commit=True)
    row = next(r for r in fixes.load(ref, root) if r.get("id") == rec["line_id"])
    fixes.change(ref, root, row["by"], drop=row)
    return new.index(rec["line_id"])


def answer(ref: str, line: int, root: Path = Path("."), text: str | None = None,
           note: str = "", commit: bool = False, strict: bool = False) -> dict:
    """The editor's reading of one line, `text` or the line as it stands: into the page's
    text and onto the line. A `{key}` is written out, and a lookalike the text's `folds`
    know is put right. `strict`, for a command, which a model types, refuses what is
    likelier a slip (`names.strange`); the editor at the scan is only told (`hand`). A line
    of a finished page that was boxed since goes into the page with its text, and `line` is
    then its index there."""
    import time

    from lxml import etree

    from . import rulings_db as db
    from .detectors import unlicensed_marks
    from .line_order import lay_text, write_tree
    from .readings import GT_STORE
    ref = norm_ref(ref)
    rec, path = page_line(ref, line, root), text_source(ref, root)[0]
    was = rec["text"]
    now = was if text is None else keying.rules(root).fold(_nfd(_value(text, "text", root)[0]))
    if strict and now != was:
        _hold(ref, line, names.strange(text or "", now, was, root))
    if bad := unlicensed_marks(now, keying.rules(root)):
        raise ValueError(f"{ref} line {line}: unlicensed mark: " + "; ".join(
            f"{h['mark']} on {h['base']} in {h['context']!r}" for h in bad))
    boxed = rec["src"] == "corr"
    if boxed and str(path.parent.relative_to(root)) != GT_STORE:
        raise ValueError(f"{ref} line {line} was boxed after the page was accepted: a reader "
                         f"reads it first, then `harness reading accept {ref} --commit`")
    rep = {"ref": ref, "line": line, "was": was, "now": now,
           "store": str(path.parent.relative_to(root)), "written": False}
    if not commit:
        return rep
    if boxed:
        line = _place(ref, rec, now, root, path)
    else:
        tree = etree.parse(str(path))
        lay_text(tree, {rec["line_id"]: now})
    held = {str(i): {k: v.get(k, "") for k in ("text", "note", "misprint", "meant")}
            for i, v in load_decisions(ref, root).items()}
    held[str(line)] = {"text": now, "note": note}
    save_decisions(ref, held, root, stamp=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    # Written even where the text stands: the page built from it now says whose it is.
    if not boxed:
        write_tree(tree, path)
    with db.one_save(root) as save:
        if now != was:
            save.wrote(path)
        _keep_as_printed(ref, line, rec["line_id"], now, root)
    return rep | {"line": line, "written": True}


def _hold(ref: str, line: int, odd: list[str]) -> None:
    if odd:
        raise ValueError(f"{ref} line {line}: " + "; ".join(odd) + ". A native word is given "
                         "by its {key}, one the book has nowhere else as {?key}. Nothing was "
                         "written")


def _keep_as_printed(ref: str, line: int, line_id: str, now: str, root: Path) -> None:
    """A word the reader said is printed so, a second read otherwise, and the editor's
    answer leaves standing: it is as printed on their word, and no check asks again."""
    from . import rulings_db as db
    split = {_nfd(w["form"]) for w in kept(ref, root)
             if int(w["line"]) == line and w["agrees"] is False}
    said = load_proposal(ref, root)[line] if split else {}
    for form, why in (said.get("as_printed") or {}).items():
        if (f := _nfd(form)) in split and f in now and not keeps_a_mark(f, now):
            db.rule(root, "as_printed", {"line": line_id, "form": f, "note": why})


def dismiss(ref: str, line: int, root: Path, form: str, commit: bool = False) -> list[dict]:
    """Take a misprint away, the reader's or the editor's own, and say nothing of the word:
    its ruling goes, or the editor's that it is meant so, and the reader's word for it, which
    would bring it back. The journals of both keep what went."""
    import json

    from . import rulings_db as db
    from .proposal_check import _form, _write_json
    ref, form = norm_ref(ref), _form(form.strip(), root)
    rec = _lines(ref, root).get(line)
    gone = [(t, r) for t, c in (("misprint", "printed"), ("as_printed", "form"))
            for r in db.stored(root, t) if rec and (r["line"], r[c]) == (rec["line_id"], form)
            and (t == "misprint" or r["review"] == "ed")]
    path, said, src = proposal_path(ref, root), {}, ""
    if path.exists():
        src = path.read_text(encoding="utf-8")
        read = json.loads(src)
        mine = (read.get("lines") or {}).get(str(line)) or {}
        said = {p: c for p, c in (mine.get("misprint") or {}).items()
                if form in (_nfd(p), whole_word(p, c, mine.get("text") or "")[0])}
    if commit:
        with db.one_save(root) as save:
            for t, r in gone:
                db.withdraw_row(root, t, r, "ed")
            if said:
                save.wrote(path)
    if commit and said:
        was = mine["misprint"]
        left = {p: c for p, c in was.items() if p not in said}
        mine.update(misprint=left) if left else mine.pop("misprint")
        _write_json(path, read, src, {"by": "dismissed by the editor", "field": "misprint",
                                      "edits": [{"line": str(line), "from": was, "to": left}]})
    return [{"ref": ref, "line": line, "printed": form, "withdrawn": len(gone),
             "unsaid": len(said), "written": bool(commit and (gone or said))}]


def rule(ref: str, line: int, root: Path, said: str, meant: bool, note: str = "",
         commit: bool = False, strict: bool = False) -> list[dict]:
    """The editor's yes or no to a misprint: `printed => corrected` makes the `misprint` row
    theirs; `form => why`, with `meant`, an `as_printed` one, and takes a misprint row back.
    A correction is held to what `answer` holds a line to."""
    from . import rulings_db as db
    ref = norm_ref(ref)
    rec = page_line(ref, line, root)
    line_id, out = rec["line_id"], []
    has = rec.get("text") or ""
    for left, right in _said(said, "as_printed" if meant else "misprint", root).items():
        if not meant:
            left, right = whole_word(left, keying.rules(root).fold(right), has)
            if strict:
                # The printed word again: broken across two lines, it is not whole on this one.
                _hold(ref, line, names.strange(said, right, f"{has} {left}", root))
        old, new = ("misprint", "as_printed") if meant else ("as_printed", "misprint")
        col = {"misprint": "printed", "as_printed": "form"}[old]
        gone = [r for r in db.stored(root, old) if (r["line"], r[col]) == (line_id, left)]
        row = ({"line": line_id, "form": left, "note": note or right} if meant else
               {"line": line_id, "printed": left, "corrected": right, "note": note})
        if not meant and (why := db.misplaced(root, new, row)):
            raise ValueError(f"{ref} line {line}: {why}")
        with db.one_save(root):
            for r in gone if commit else ():
                db.withdraw_row(root, old, r, "ed")
            done = db.rule(root, new, row, commit=commit)["committed"]
        out.append({"ref": ref, "line": line, "table": new, "printed": left, "said": right,
                    "withdrawn": len(gone), "written": bool(done)})
    return out

