"""One round of agents ruling on what a book's text leaves open.

A round's batches are cut once, when it is queued, and kept as they were cut
(`review/_rounds/ID/queue.json`), so an agent may start at any time and finds the questions
it was meant to have. Each round has a folder of its own: any number run at once, and none
waits on another. What a round *answered* is in the rulings database, not here.
"""
from __future__ import annotations

import json
import re
from itertools import pairwise
from pathlib import Path

from . import questions as Q
from .dispatch import take

DIR = Path("review/_rounds")
#: Where an agent writes its rows, from the repo's root.
BATCHES = Path("scratch/rulings")
#: At most this many words in a batch, and about this many pages in a run of pages.
WORDS, PAGES = 20, 20
#: And no more than this of evidence, so that one print of a batch is read whole.
CHARS = 24_000


class NoRound(ValueError):
    """There is no such round, or it cannot be cut."""


def folder(root: Path, id_: str) -> Path:
    if not re.fullmatch(r"[\w.-]+", id_):
        raise NoRound(f"round {id_!r}: letters, digits, `.`, `_` and `-`")
    return Path(root) / DIR / id_


def load(root: Path, id_: str) -> dict:
    path = folder(root, id_) / "queue.json"
    if not path.exists():
        raise NoRound(f"no round {id_} is queued here: `ruling queue {id_} … --what … --by …`")
    return json.loads(path.read_text(encoding="utf-8"))


def here(root: Path) -> list[str]:
    """The rounds queued in this book, by name."""
    return sorted(p.parent.name for p in (Path(root) / DIR).glob("*/queue.json"))


def _state(root: Path, id_: str, batch: str) -> str:
    at = folder(root, id_)
    if (at / "back" / batch).exists():
        return "back"
    return "out" if (at / "claims" / batch).exists() else "waiting"


def elsewhere(root: Path, but: str = "") -> dict[tuple[str, str], str]:
    """`{(kind, row): round}` for every question another round has with an agent, or is about
    to: one already back leaves what it did not answer to whoever asks next."""
    return {(kind, row): id_ for id_ in here(root) if id_ != but
            for b in load(root, id_)["batches"] if _state(root, id_, b["id"]) != "back"
            for kind, rows in b["asks"].items() for row in rows}


def _size(rows: list[dict]) -> int:
    return len(json.dumps(rows, ensure_ascii=False))


def _words(root: Path, asked: dict[str, list[dict]]) -> list[dict[str, list[dict]]]:
    """The word agent's batches: words in the order they first occur, and the hyphens shared
    out among them."""
    words = Q.full("word", asked["word"], root)
    runs: list[list[dict]] = []
    for w in words:
        if not runs or len(runs[-1]) >= WORDS or _size([*runs[-1], w]) > CHARS:
            runs.append([])
        runs[-1].append(w)
    hyphens = Q.full("hyphen", asked["hyphen"], root)
    each = -(-len(hyphens) // max(len(runs), 1))
    if each > WORDS or not runs:
        each = WORDS
        runs += [[] for _ in range(-(-len(hyphens) // each) - len(runs))]
    return [{k: v for k, v in (("word", run), ("hyphen", hyphens[i * each:(i + 1) * each]))
             if v} for i, run in enumerate(runs)]


def _pages(root: Path, asked: dict[str, list[dict]]) -> list[dict[str, list[dict]]]:
    """The layout agent's batches: runs of pages, never parted at a turn that is asked about
    or between two blocks either side of one."""
    by: dict[str, dict[str, list[dict]]] = {}
    for kind in ("band", "page_join", "note_runover", "compound"):
        for r in Q.full(kind, asked[kind], root):
            by.setdefault(r["ref"], {}).setdefault(kind, []).append(r)
    refs = sorted(by)
    tied = {b for a, b in pairwise(refs)
            if any(r["prev"] == a for r in by[b].get("page_join", ()))}
    out: list[dict[str, list[dict]]] = []
    n = 0
    for ref in refs:
        if not out or (ref not in tied
                       and (n >= PAGES or _size([out[-1], by[ref]]) > CHARS)):
            out.append({})
            n = 0
        n += 1
        for kind, rows in by[ref].items():
            out[-1].setdefault(kind, []).extend(rows)
    return out


def cut(root: Path, id_: str, refs: list[str], by: str, tick=None,
        only: set[str] | None = None) -> dict:
    """The round's batches as they would be dealt out, writing nothing. `only` is the words
    to ask about, and nothing else then is."""
    asked = Q.ask(root, refs, tuple(k for k, v in Q.KINDS.items() if v.agent)
                  if only is None else ("word",), tick)
    if only is not None:
        asked = {**dict.fromkeys(Q.KINDS, []),
                 "word": [r for r in asked["word"] if r["form"] in only]}
    taken = elsewhere(root, id_)
    skipped = {k: [r for r in rows if (k, r["row"]) in taken] for k, rows in asked.items()}
    asked = {k: [r for r in rows if (k, r["row"]) not in taken] for k, rows in asked.items()}
    batches = []
    for agent, deal in (("layout", _pages), ("word", _words)):
        for n, given in enumerate(deal(root, asked), 1):
            batches.append({
                "id": f"{agent}-{n:02}", "agent": agent, "questions": given,
                "asks": {k: [r["row"] if "row" in r else r["key"] or r["form"] for r in rows]
                         for k, rows in given.items()}})
    return {"round": id_, "by": by, "refs": refs, "batches": batches,
            "elsewhere": sum(map(len, skipped.values()))}


def queue(root: Path, cut_: dict) -> None:
    """Keep a cut round where its agents will claim from it. Never over another."""
    at = folder(root, cut_["round"])
    if (at / "queue.json").exists():
        raise NoRound(f"round {cut_['round']} is queued already: name another. Any number "
                      "may run at once")
    (at / "claims").mkdir(parents=True, exist_ok=True)
    (at / "back").mkdir(exist_ok=True)
    (at / "queue.json").write_text(json.dumps(cut_, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")


def file_of(id_: str, batch: str) -> Path:
    return BATCHES / f"{id_}-{batch}.md"


def claim(root: Path, id_: str, agent: str) -> dict | None:
    """Take the round's next batch for this kind of agent, or None where all are taken."""
    round_ = load(root, id_)
    for b in round_["batches"]:
        if b["agent"] == agent and take(folder(root, id_) / "claims" / b["id"]):
            return {**b, "round": id_, "by": round_["by"], "file": str(file_of(id_, b["id"]))}
    return None


def came_back(root: Path, id_: str, paths: list[Path]) -> None:
    """Note that a batch's rows are in, by the file they came in."""
    at = folder(root, id_)
    if (at / "queue.json").exists():
        named = {str(file_of(id_, b["id"]).name): b["id"] for b in load(root, id_)["batches"]}
        for p in paths:
            if b := named.get(Path(p).name):
                (at / "back" / b).touch()


def release(root: Path, id_: str) -> list[str]:
    """Offer again the batches that were taken and never came back."""
    gone = [b["id"] for b in load(root, id_)["batches"] if _state(root, id_, b["id"]) == "out"]
    for b in gone:
        (folder(root, id_) / "claims" / b).unlink(missing_ok=True)
    return gone


def reconcile(root: Path, id_: str, tick=None) -> list[dict]:
    """Each batch of a round: whether it is waiting, out with an agent or back, how many
    questions it was given, and which of them are open still."""
    round_ = load(root, id_)
    kinds = tuple(dict.fromkeys(k for b in round_["batches"] for k in b["asks"]))
    asked = Q.ask(root, round_["refs"], kinds, tick)
    still = {(k, r["row"]) for k, rows in asked.items() for r in rows}
    out = []
    for b in round_["batches"]:
        state = _state(root, id_, b["id"])
        when = folder(root, id_) / "claims" / b["id"]
        left = [f"{k} {r}" for k, rows in b["asks"].items() for r in rows if (k, r) in still]
        out.append({"batch": b["id"], "state": state,
                    "claimed_at": when.read_text().strip()[:16] if when.exists() else "",
                    "asked": sum(map(len, b["asks"].values())), "open": len(left),
                    "left": "; ".join(left) if state == "back" else ""})
    return out


# --- reading its rows over --------------------------------------------------------------

#: How many rows a coordinator is handed at once.
ROWS = 40


def unread(root: Path, id_: str = "") -> list[tuple[str, dict]]:
    """`(table, row)` for each row nobody has read over: a round's, or the whole book's."""
    from . import rulings_db as db
    rows = (db.in_round(root, id_) if id_
            else {t: db.read(root, t) for t in db.TABLES})
    return [(t, r) for t, rs in rows.items() for r in rs if r["review"] == db.UNREAD]


def _doubtful(root: Path, rows: list[tuple[str, dict]]) -> dict[tuple[str, str], str]:
    """`{(table, form): why}` for the rows a coordinator should look at hardest: each a
    second witness that looks where whoever wrote the row may not, and none a verdict."""
    from .rulings import audit
    out: dict[tuple[str, str], str] = {}

    def say(table: str, form: str, why: str) -> None:
        out[table, form] = "; ".join(filter(None, (out.get((table, form)), why)))
    langs = [r for t, r in rows if t == "language"]
    if langs:
        got = audit(root, langs)
        for r in got["rare_sorts"]:
            say("language", r["form"], f"a letter rare in Chukchee: {r['sorts']}")
        for r in got["beside_another_people"]:
            say("language", r["form"], f"beside {r['names']}")
        shared = {q["quote"]: q["rows"] for q in got["shared_quotes"]}
        for r in langs:
            if n := next((n for q, n in shared.items() if q in r["note"]), 0):
                say("language", r["form"], f"its quote decides {n} rows")
    for t, r in rows:
        if r.get("lang") == "und":
            say(t, r["form"], "undetermined")
        if r.get("word"):
            say(t, r["form"], "tied to another word as its spelling")
    return out


def to_read(root: Path, id_: str, by: str, share: tuple[int, int] = (1, 1),
            size: int = ROWS) -> dict:
    """The next rows for the coordinator `by`, the doubtful first, each with the places it
    rests on. `share` K of N parts them among N coordinators, the same way each time."""
    import zlib

    from . import rulings_db as db
    from .evidence import Book, of
    from .names import keyed
    k, n = share
    left = unread(root, id_)
    named = [(t, db.row_name(root, t, r), r) for t, r in left]
    mine = [x for x in named if x[2]["by"] != by]
    my = [x for x in mine if zlib.crc32(f"{x[0]} {x[1]}".encode()) % n == k - 1]
    why = _doubtful(root, [(t, r) for t, _, r in my])
    my.sort(key=lambda x: (x[0] != db.DOUBT and (x[0], x[2].get("form")) not in why))
    book = Book(root) if my else None
    out = []
    for t, name, r in my[:size]:
        out.append({
            "table": t, "row": name,
            **{c: keyed(r[c], root) for c in (*db.TABLES[t].key, *db.TABLES[t].answer)
               if c != "seen" and r[c]},
            "note": keyed(r["note"], root), "by": r["by"],
            "look": why.get((t, r.get("form", "")), ""),
            "at": [keyed(s, root) for s in _places(root, book, t, r, of)]})
    return {"unread": len(left), "yours": len(my), "written_by_you": len(named) - len(mine),
            "rows": out}


def _places(root: Path, book, table: str, r: dict, of) -> list[str]:
    """What a row rests on. A doubt rests on what the row it doubts does."""
    from . import rulings_db as db
    if table != db.DOUBT:
        return of(book, table, r)
    about = next((x for x in db.stored(root, r["about"])
                  if db.row_name(root, r["about"], x) == r["named"]), None)
    if about is None:
        try:
            return of(book, r["about"], db.of_name(root, r["about"], r["named"]))
        except ValueError:
            return []
    says = ", ".join(f"{c} {about[c]}" for c in db.TABLES[r["about"]].answer
                     if c != "seen" and about[c])
    return [f"the row stands: {says} ({about['by']}, read by {about['review']})",
            *of(book, r["about"], about)]
