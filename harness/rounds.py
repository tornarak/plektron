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
from unicodedata import normalize

from . import questions as Q
from .dispatch import take
from .names import expand

DIR = Path("review/_rounds")
#: Where an agent writes its rows, from the repo's root.
BATCHES = Path("scratch/rulings")
#: At most this many words in a batch, and about this many pages in a run of pages.
WORDS, PAGES = 20, 20
#: And no more than this of evidence, so that one print of a batch is read whole: what an
#: agent is shown of a command ends at some 30,000 bytes, and a Cyrillic letter is two.
BYTES = 24_000
#: The longer side of the copy of a picture an agent looks at, in pixels.
LOOK = 1200


class NoRound(ValueError):
    """There is no such round, or it cannot be cut."""


def folder(root: Path, id_: str, under: Path = DIR) -> Path:
    if not re.fullmatch(r"[\w.-]+", id_):
        raise NoRound(f"round {id_!r}: letters, digits, `.`, `_` and `-`")
    return Path(root) / under / id_


def load(root: Path, id_: str, under: Path = DIR) -> dict:
    path = folder(root, id_, under) / "queue.json"
    if not path.exists():
        how = f"ruling queue {id_} … --what … --by …" if under == DIR else f"issue queue {id_} …"
        raise NoRound(f"no round {id_} is queued here: `{how}`")
    return json.loads(path.read_text(encoding="utf-8"))


def here(root: Path, under: Path = DIR) -> list[str]:
    """The rounds queued in this book, by name."""
    return sorted(p.parent.name for p in (Path(root) / under).glob("*/queue.json"))


def _state(root: Path, id_: str, batch: str, under: Path = DIR) -> str:
    at = folder(root, id_, under)
    if (at / "back" / batch).exists():
        return "back"
    return "out" if (at / "claims" / batch).exists() else "waiting"


def elsewhere(root: Path, but: str = "") -> dict[tuple[str, str], str]:
    """`{(kind, row): round}` for every question another round has with an agent, or is about
    to: one already back leaves what it did not answer to whoever asks next."""
    return {(kind, row): id_ for id_ in here(root) if id_ != but
            for b in load(root, id_)["batches"] if _state(root, id_, b["id"]) != "back"
            for kind, rows in b["asks"].items() for row in rows}


def _row(root: Path, kind: str, q: dict) -> str:
    """The name a question goes by, off the question as it is handed out."""
    if kind in ("no_entry", "which_entry"):
        from .rulings_db import row_name
        return row_name(root, "entity_link", {"line": q.get("line", ""), "form": expand(
            q["name"], root).text})
    return q["row"] if "row" in q else q["key"] or q["form"]


def _named(row: str) -> str:
    """The name in an entry question's `row`, its line left off."""
    return normalize("NFD", row.split("/", 1)[1])


def read_names(path: Path) -> set[str]:
    """The names a file lists, one on a line, a native one as its `{key}`."""
    return {normalize("NFD", s).strip("{}")
            for line in path.read_text(encoding="utf-8").splitlines()
            if (s := line.strip()) and not s.startswith("#")}


def _size(rows: object) -> int:
    return len(json.dumps(rows, ensure_ascii=False).encode())


def _words(root: Path, asked: dict[str, list[dict]]) -> list[dict[str, list[dict]]]:
    """The word agent's batches: words in the order they first occur, and the hyphens shared
    out among them. **A word whose hyphen is asked about waits for the next round** (`cut`)."""
    words = Q.full("word", asked["word"], root)
    runs: list[list[dict]] = []
    for w in words:
        if not runs or len(runs[-1]) >= WORDS or _size([*runs[-1], w]) > BYTES:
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
                       and (n >= PAGES or _size([out[-1], by[ref]]) > BYTES)):
            out.append({})
            n = 0
        n += 1
        for kind, rows in by[ref].items():
            out[-1].setdefault(kind, []).extend(rows)
    return out


def _entries(root: Path, asked: dict[str, list[dict]]) -> list[dict[str, list[dict]]]:
    """The entry agent's batches: names, those that may be one thing kept in one batch, and
    the lines whose name several entries have."""
    from .entity_batch import tied, together
    names = Q.full("no_entry", rows := tied(root, asked["no_entry"]), root)
    by = {r["row"]: q for r, q in zip(rows, names, strict=True)}
    lines = Q.full("which_entry", asked["which_entry"], root)
    groups = [("no_entry", [by[r["row"]] for r in g]) for g in together(rows)]
    for form in dict.fromkeys(q["name"] for q in lines):
        groups.append(("which_entry", [q for q in lines if q["name"] == form]))
    out: list[dict[str, list[dict]]] = []
    for kind, group in groups:
        for i in range(0, len(group), WORDS):
            part = group[i:i + WORDS]
            if not out or sum(map(len, out[-1].values())) + len(part) > WORDS \
                    or _size([out[-1], part]) > BYTES:
                out.append({})
            out[-1].setdefault(kind, []).extend(part)
    return out


def _pictures(root: Path, asked: dict[str, list[dict]]) -> list[dict[str, list[dict]]]:
    """The picture agent's batches, in the book's order."""
    rows = Q.full("picture_text", asked["picture_text"], root)
    return [{"picture_text": rows[i:i + WORDS]} for i in range(0, len(rows), WORDS)]


def cut(root: Path, id_: str, refs: list[str], by: str, tick=None,
        only: set[str] | None = None, agents: tuple[str, ...] = ("layout", "word"),
        names: set[str] | None = None) -> dict:
    """The round's batches as they would be dealt out to `agents`, writing nothing. `only` is
    the words to ask about, and nothing else then is. `names` is the names of the entry
    agents' questions, by key: of those no entry covers, and of the lines several could."""
    asked = Q.ask(root, refs, tuple(k for k, v in Q.KINDS.items() if v.agent in agents)
                  if only is None else ("word",), tick)
    if only is not None:
        asked["word"] = [r for r in asked["word"] if r["form"] in only]
    asked = {**dict.fromkeys(Q.KINDS, []), **asked}
    if names is not None:
        for k in ("no_entry", "which_entry"):
            asked[k] = [r for r in asked[k] if _named(r["row"]) in names]
        found = {_named(r["row"]) for k in ("no_entry", "which_entry") for r in asked[k]}
        if lost := sorted(names - found):
            raise NoRound(f"nothing is asked of {', '.join(lost)}: `ruling open --kind "
                          "no_entry` has each name as it is asked")
    # A hyphen ruled `close` takes the hyphened form out of the book, and the rows another batch
    # had written of it then named no word: all 31 such words of one round were dealt apart.
    broken = {r["word"] for r in asked["hyphen"]}
    held = [r for r in asked["word"] if r["form"] in broken]
    asked["word"] = [r for r in asked["word"] if r["form"] not in broken]
    # Nobody says what a picture shows who has not seen it.
    away = [r["row"] for r in asked["picture_text"] if not r["look"]]
    asked["picture_text"] = [r for r in asked["picture_text"] if r["look"]]
    taken = elsewhere(root, id_)
    skipped = {k: [r for r in rows if (k, r["row"]) in taken] for k, rows in asked.items()}
    asked = {k: [r for r in rows if (k, r["row"]) not in taken] for k, rows in asked.items()}
    batches = []
    for agent, deal in (("layout", _pages), ("word", _words), ("entry", _entries),
                        ("picture", _pictures)):
        for n, given in enumerate(deal(root, asked), 1):
            batches.append({
                "id": f"{agent}-{n:02}", "agent": agent, "questions": given,
                "asks": {k: [_row(root, k, r) for r in rows]
                         for k, rows in given.items()}})
    return {"round": id_, "by": by, "refs": refs, "batches": batches, "not_here": away,
            "after_hyphen": [r["form"] for r in held], "elsewhere": sum(map(len, skipped.values()))}


def queue(root: Path, cut_: dict, under: Path = DIR) -> None:
    """Keep a cut round where its agents will claim from it. Never over another."""
    at = folder(root, cut_["round"], under)
    if (at / "queue.json").exists():
        raise NoRound(f"round {cut_['round']} is queued already: name another. Any number "
                      "may run at once")
    (at / "claims").mkdir(parents=True, exist_ok=True)
    (at / "back").mkdir(exist_ok=True)
    (at / "queue.json").write_text(json.dumps(cut_, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")


def file_of(id_: str, batch: str) -> Path:
    return BATCHES / f"{id_}-{batch}.md"


def claim(root: Path, id_: str, agent: str, batch: str = "") -> dict | None:
    """Take the round's next batch for this kind of agent, or the one named; None where all
    are taken, or that one is."""
    round_ = load(root, id_)
    for b in round_["batches"]:
        if b["agent"] == agent and batch in ("", b["id"]) and take(folder(root, id_) / "claims" / b["id"]):
            if rows := b["questions"].get("picture_text"):
                b = {**b, "questions": {"picture_text": _copies(id_, b["id"], rows)}}
            else:
                b = {**b, "questions": _in_one_print(b["questions"])}
            return {**b, "round": id_, "by": round_["by"],
                    # Whole: a second ruling's book is a copy with a `scratch` of its own.
                    "file": str(file_of(id_, b["id"]).absolute())}
    return None


def _in_one_print(questions: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """The questions with no more of a word's lines than one print shows: a hero of the tales
    stands on hundreds. The lines its pages' readers noted something on stay, and of the
    others some from all over the book; `more_lines` counts what is left out."""
    over = _size(questions) - BYTES
    if over <= 0 or not (words := questions.get("word")):
        return questions
    most = max(words, key=lambda w: _size(w["occurrences"]))
    lines = most["occurrences"]
    room = _size(lines) - over
    noted = [i for i, o in enumerate(lines) if o.get("said")]
    rest = [i for i, o in enumerate(lines) if not o.get("said")]
    # Every 2nd, then every 4th from between them …: wherever it stops, all of the book.
    step = 1 << len(rest).bit_length()
    spread: dict[int, None] = {}
    while step := step // 2:
        spread |= dict.fromkeys(rest[::step])
    keep: set[int] = set()
    for i in [*noted, *spread]:
        if (room := room - _size(lines[i]) - 2) < 0:
            break
        keep.add(i)
    cut_ = {**most, "occurrences": [o for i, o in enumerate(lines) if i in keep],
            "more_lines": len(lines) - len(keep)}
    return {**questions, "word": [cut_ if w is most else w for w in words]}


def _copies(id_: str, batch: str, rows: list[dict]) -> list[dict]:
    """Each picture's `look` made a copy beside the batch, of a size to look at and with a name
    that says it is a picture, which a kept file of Commons' has not."""
    from .epub.package import jpeg
    BATCHES.mkdir(parents=True, exist_ok=True)
    out = []
    for n, r in enumerate(rows, 1):
        at = file_of(id_, batch).with_suffix("").absolute()
        at = at.with_name(f"{at.name}-{n:02}.jpg")
        at.write_bytes(jpeg(Path(r["look"]), side=LOOK))
        out.append({**r, "look": str(at)})
    return out


def batch_of(root: Path, id_: str, paths: list[Path]) -> dict | None:
    """The batch of a round that a file answers, by the file's name."""
    if (folder(root, id_) / "queue.json").exists():
        names = {Path(p).name for p in paths}
        for b in load(root, id_)["batches"]:
            if file_of(id_, b["id"]).name in names:
                return b
    return None


def came_back(root: Path, id_: str, paths: list[Path], made: dict | None = None) -> None:
    """Note that a batch's rows are in, by the file they came in, and what it `made` in the
    entry store, which keeps no rounds of its own."""
    for p in paths:
        if b := batch_of(root, id_, [p]):
            at = folder(root, id_) / "back" / b["id"]
            had = json.loads(at.read_text() or "{}") if at.exists() else {}
            for k, v in (made or {}).items():
                had[k] = [*had.get(k, ()), *map(list, v)] if k == "spellings" else [
                    *had.get(k, ()), *v]
            at.write_text(json.dumps(had, ensure_ascii=False) + "\n" if had else "",
                          encoding="utf-8")


def filed(root: Path, id_: str) -> dict[str, list]:
    """What a round's batches made in the entry store: `entries`, and `spellings`, each an
    entry and a form."""
    out: dict[str, list] = {"entries": [], "spellings": []}
    for p in sorted((folder(root, id_) / "back").glob("*")):
        for k, v in json.loads(p.read_text(encoding="utf-8") or "{}").items():
            out[k] += v
    return out


def release(root: Path, id_: str, under: Path = DIR) -> list[str]:
    """Offer again the batches that were taken and never came back."""
    gone = [b["id"] for b in load(root, id_, under)["batches"]
            if _state(root, id_, b["id"], under) == "out"]
    for b in gone:
        (folder(root, id_, under) / "claims" / b).unlink(missing_ok=True)
    return gone


def withdraw(root: Path, id_: str) -> list[str]:
    """Take out of a round the batches no agent has taken: what they ask is open again to
    whoever asks next. One taken or back stays."""
    round_ = load(root, id_)
    gone = [b["id"] for b in round_["batches"] if _state(root, id_, b["id"]) == "waiting"]
    round_["batches"] = [b for b in round_["batches"] if b["id"] not in gone]
    (folder(root, id_) / "queue.json").write_text(
        json.dumps(round_, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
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
        if t == "dictionary" and r["word"]:
            say(t, r["form"], "tied to another word as its spelling")
    return out


def to_read(root: Path, id_: str, by: str, share: tuple[int, int] = (1, 1),
            size: int = ROWS) -> dict:
    """The next rows for the coordinator `by`, the doubtful first, each with the places it
    rests on. `share` K of N parts them among N coordinators, the same way each time."""
    from .look import look
    from .text import held
    with held(), look():
        return _to_read(root, id_, by, share, size)


def _to_read(root: Path, id_: str, by: str, share: tuple[int, int], size: int) -> dict:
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
    # An entry is no row of the database, and is read with the lines it stands on.
    from . import entity_batch
    theirs = entity_batch.unread(root, id_)
    ours = [x for x in theirs if x[2]["by"] != by and
            zlib.crc32(f"{x[0]} {x[1]} {x[2].get('form', '')}".encode()) % n == k - 1]
    out = entity_batch.to_read(root, ours[:size])
    for t, name, r in my[:size - len(out)]:
        out.append({
            "table": t, "row": name,
            **{c: keyed(r[c], root) for c in (*db.TABLES[t].key, *db.TABLES[t].answer)
               if c != "seen" and r[c]},
            "note": keyed(r["note"], root), "by": r["by"],
            "look": why.get((t, r.get("form", "")), ""),
            "at": [keyed(s, root) for s in _places(root, book, t, r, of)]})
    return {"unread": len(left) + len(theirs), "yours": len(my) + len(ours),
            "written_by_you": len(named) - len(mine)
            + sum(x[2]["by"] == by for x in theirs),
            "rows": out}


def answered(root: Path, by: str, path: Path, round_: str = "",
             commit: bool = False) -> dict | None:
    """What a coordinator's file says of rows, entries and spellings, taken in all of it or
    none; None where it says nothing."""
    from . import entity_batch
    from . import rulings_db as db
    rows, errors = db.parse(root, [path], reading=True, but="entry")
    says = [v for v in db.verdicts([path]) if v["table"] not in ("entry", "spelling")]
    if not (rows or says or errors or entity_batch.Batch(root, [path], reading=True)):
        return None
    with db._alone(root):
        for now in (False, True):               # every part tried before any is written
            if now and (errors or not commit):
                break
            both = [f(now) for f in (
                lambda now: entity_batch.read_over(root, by, [path], now),
                lambda now: db.read_over(root, by, rows, says, round_, now))]
            errors += [e for got in both for e in got["errors"]]
    return {**{k: sum(got[k] for got in both) for k in ("right", "changed", "dropped")},
            "errors": errors, "committed": bool(commit and not errors)}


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
