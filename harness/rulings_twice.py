"""Words ruled twice: a random share of what a model has ruled, ruled again by an agent that
sees nothing of the first ruling, to measure how many errors get past the coordinator.

**It stops nothing.** The first ruling stands; where the two differ the difference is a doubt,
the editor's to settle, and the error rate is what those answers show. A mistake both make is
not seen, so the rate is a floor.

Which words is `readings.drawn_at`'s, fixed by the word, and the share is the book's
(`read_twice` in its manifest). The second agent works in a copy of the book (`lay`) whose
database lacks the drawn words' rows.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import questions as Q
from . import rounds as R
from . import rulings_db as db
from . import twice as T
from .layout import read_twice, stem, workspace_root
from .readings import drawn_at

#: Each word ruled twice: its two rulings. Tracked, since the first is written over when the
#: editor answers.
STORE = "data/rulings_twice.json"
_SAID = ("lang", "word", "tags", "same_as", "gloss", "description")


def load(root: Path) -> dict[str, dict]:
    p = Path(root) / STORE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def now(root: Path) -> dict[str, dict]:
    """`{word: its ruling}` for every word with a language of its own."""
    means = {r["form"]: r for r in db.stored(root, "dictionary")}
    return {r["form"]: {"lang": r["lang"], **{c: means.get(r["form"], {}).get(c, "")
                                              for c in _SAID[1:]},
                        "by": r["by"], "review": r["review"]}
            for r in db.stored(root, "language")}


def drawn(root: Path) -> list[str]:
    """The words to be ruled twice: of those a model ruled and a coordinator has read, a
    random share, and every one already ruled twice."""
    share, done = read_twice(root), load(root)
    from .rulings import is_phrase
    return sorted({f for f, r in now(root).items()
                   if r["review"].startswith("model:") and not is_phrase(f)
                   and drawn_at(f"{stem(root)}:{f}:ruled twice") < share} | {*done})


def copy_of(root: Path) -> Path:
    return T.copy_of(root, "rulings")


def lay(words: list[str], root: Path, by: str, tick=None) -> tuple[Path, str]:
    """Lay out the copy with these words unruled, and queue a round over them in it: the
    copy's root and the round's name."""
    root, copy = Path(root), copy_of(root)
    top, ws, out = T.top_of(copy, root), workspace_root(root), {*words}
    if top.exists():
        raise ValueError(f"{top} is laid out already")
    if ws:
        T.link(ws, top, lambda n: n in (root.resolve().name, db.DIR))
    T.link(root, copy, lambda n: n in ("review", "tei", db.DIR))
    # A page as built says what language its words were ruled.
    T.link(root / "tei", copy / "tei", lambda n: n.startswith(f"{stem(root)}-"))
    T.link(root / "review", copy / "review", lambda n: n.startswith("_"))
    names = {db.row_name(root, t, {"form": w}) for w in out for t in ("language", "dictionary")}
    db.copy_less(root, copy, [(t, r) for t in ("language", "language_here", "dictionary")
                              for r in db.stored(root, t)
                              if r["form"] in out or r.get("word") in out]
                 # A doubt says how its word was first ruled.
                 + [(db.DOUBT, r) for r in db.stored(root, db.DOUBT) if r["named"] in names])
    id_ = f"twice-{root.resolve().name}-{len(load(root))}"
    db.set_round(copy, id_, what="words ruled a second time")
    cut = R.cut(copy, id_, Q.pages(copy), by, tick, only=out)
    R.queue(copy, cut)
    return copy, id_


def laid(root: Path) -> str:
    """The round out in the copy, or blank where there is none."""
    return next(iter(R.here(copy_of(root))), "")


def differ(first: dict, second: dict) -> list[str]:
    """In what two rulings of one word are two answers. How each describes it is not one."""
    def words(s: str) -> str:
        return " ".join(re.findall(r"\w+", s.casefold()))
    out = [c for c in ("lang", "word", "tags", "same_as") if {*first[c].split()} != {*second[c].split()}]
    a, b = words(first["gloss"]), words(second["gloss"])
    if bool(a) != bool(b) or (a not in b and b not in a):
        out.append("gloss")
    return out


def take(root: Path) -> dict:
    """Bring the second rulings home once every batch is back, each difference a doubt for
    the editor: `{state, words, differ}`."""
    copy = copy_of(root)
    if not (id_ := laid(root)):
        return {"state": "none out", "words": 0, "differ": 0}
    batches = R.load(copy, id_)
    if any(R._state(copy, id_, b["id"]) != "back" for b in batches["batches"]):
        return {"state": "being ruled", "words": 0, "differ": 0}
    here, there, got = now(root), now(copy), load(root)
    asked = {x["form"] for b in batches["batches"] for x in b["questions"].get("word", ())}
    new = {f: {"first": {c: here[f][c] for c in _SAID}, "by": here[f]["by"],
               "read_by": here[f]["review"],
               "second": {c: there[f][c] for c in _SAID} if f in there else None}
           for f in sorted(asked) if f in here and f not in got}
    doubts = []
    for f, x in new.items():
        for c in differ(x["first"], x["second"]) if x["second"] else ():
            t = "language" if c == "lang" else "dictionary"
            doubts.append({"about": t, "named": db.row_name(root, t, {"form": f}),
                           "answer": f"{c}={x['second'][c]}",
                           "note": f"ruled twice: the second agent's {c}"})
    if doubts:
        got_ = db.write(root, {db.DOUBT: doubts}, batches["by"], put=True, read=True)
        if got_["errors"]:
            raise ValueError("; ".join(got_["errors"]))
    p = Path(root) / STORE
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps({**got, **new}, ensure_ascii=False, indent=1, sort_keys=True)
                 + "\n", encoding="utf-8")
    top = T.top_of(copy, root)
    shutil.rmtree(top)                              # links and all; nothing they point at
    if workspace_root(root):
        shutil.rmtree(top.parent)                   # the copy's own folder, strays and all
    return {"state": "ruled twice", "words": len(new), "differ": len({d["named"]
                                                                      for d in doubts})}


def measure(root: Path) -> dict:
    """What the words ruled twice show: how many differ, how many of those the editor has
    settled, and in how many of the settled the first ruling was wrong."""
    here = now(root)
    two = {f: x for f, x in load(root).items() if x["second"]}
    apart = {f: differ(x["first"], x["second"]) for f, x in two.items()}
    apart = {f: c for f, c in apart.items() if c}
    means = {r["form"]: r["review"] for r in db.stored(root, "dictionary")}
    open_ = {f for f, cs in apart.items() if f in here and any(
        (here[f]["review"] if c == "lang" else means.get(f)) != "ed" for c in cs)}
    wrong = {f for f in apart if f in here and f not in open_
             and differ(two[f]["first"], here[f])}
    return {"twice": len(two), "differ": len(apart), "open": len(open_), "wrong": len(wrong)}
