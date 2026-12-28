"""The editor's answer to one question, in whichever table it belongs (`ruling answer`, and
`ruling edit`, whose every save is one of these)."""
from __future__ import annotations

import unicodedata
from pathlib import Path

from . import rulings_db as db
from .refs import norm_ref, ref_of_line
from .rulings import Malformed, _book_text, unprinted


def settable(table: str) -> tuple[str, ...]:
    """The columns an answer to a row of `table` may give."""
    return (*(c for c in db.TABLES[table].answer if c != "seen"), "note")


def place(root: Path, table: str, name: str) -> str:
    """A row's name with a page in place of the misprint's line made that line, where only
    one line of the page prints it."""
    ref, _, printed = name.partition("/")
    try:
        ref = norm_ref(ref)
    except ValueError:
        return name
    if table != "misprint":
        return name
    from .names import expand
    text = expand(printed, root).text
    found = db.misprint_lines(root, ref, text) if text else []
    if len(found) == 1 and found[0]["times"] == 1:
        return f"{found[0]['line']}/{printed}"
    raise db.DbError(f"{ref} prints {printed!r} on "
                     + ("no line" if not found else "; ".join(
                         f"{x['line']} ×{x['times']}: {x['text']}" for x in found)
                        + ". Name one of these lines in place of the page"))


def _seen(root: Path, r: dict) -> str:
    """The fingerprint a `band` row keeps of its block, as it stands."""
    from .rulings import band_seen
    rows = db._page(root, ref_of_line(r["first"]))
    ids = [x.get("line_id") for x in rows]
    if r["first"] not in ids or r["last"] not in ids:
        return ""
    return band_seen([(x["line_id"], x.get("text") or "")
                      for x in rows[ids.index(r["first"]):ids.index(r["last"]) + 1]])


def _expanded(root: Path, table: str, given: dict[str, str], r: dict,
              typed: bool) -> dict[str, str]:
    """The answer's cells, each `{key}` in them the form it names. `typed` in the browser, a
    native word may stand there in its own letters: the hand that typed it is the editor's."""
    from .names import expand, form, key_of
    out = {}
    for c, v in given.items():
        if table == "dictionary" and c == "word":
            own = unicodedata.normalize("NFD", v)
            out[c] = own if not v or (typed and key_of(own, root)) else form(root, v)
        elif table == "dictionary" and c == "same_as":
            out[c] = db.same_word(root, v) if v else ""
        elif c not in ("lang", "pattern", "entity", "seen"):
            e = expand(v, root, allowed=v if typed else " ".join(str(x) for x in r.values()))
            if e.refused:
                raise Malformed("; ".join(e.refused))
            out[c] = e.text
    return out


def answer(root: Path, table: str, names: list[str], given: dict[str, str],
           commit: bool = False, typed: bool = False) -> dict:
    """Make these rows the editor's: as they stand, or, with `given`, saying that. A row
    nobody has made yet is made. Whatever was doubted of a row goes with the answer."""
    if odd := [c for c in given if c not in settable(table)]:
        raise db.DbError(f"{table} has no {', '.join(odd)} to give: "
                         f"{', '.join(settable(table))}")
    known = {db.row_name(root, table, r): r for r in db.stored(root, table)}
    if not given and all(db._unbraced(n.strip()) in known for n in names):
        return db.ratify(root, table, names, commit)
    rows, errors = [], []
    for name in names:
        try:
            name = place(root, table, name)
        except db.DbError as e:
            errors.append(str(e))
            continue
        was = known.get(db._unbraced(name.strip()))
        try:
            r = {c: was[c] for c in db.columns(table)} if was else db.of_name(root, table, name)
            r = {c: r[c] for c in (*db.TABLES[table].key, *settable(table))}
            r |= given | _expanded(root, table, given, r, typed)
            if table == "band":
                r["seen"] = _seen(root, r)
            if why := db.misplaced(root, table, r):
                raise Malformed(why)
            if given.get("gloss") and unprinted(r["gloss"], _book_text(root)):
                raise Malformed("the gloss is not the book's words, which is what a reader is "
                                "shown it as: give your own under `description`, what it is")
        except ValueError as e:
            errors.append(f"{table} {name}: {e}")
            continue
        rows.append(r)
    if errors:
        return {"answered": 0, "errors": errors, "committed": False}
    got = db.write(root, {table: rows}, "ed", commit=commit, put=True)
    return {"answered": got["new"] + got["changed"] + got["same"], "errors": got["errors"],
            "committed": got["committed"]}


def dismiss(root: Path, table: str, names: list[str], commit: bool = False) -> dict:
    """Take away what is doubted of these rows and rule nothing."""
    want = {db._unbraced(n.strip()) for n in names}
    rows = [r for r in db.stored(root, db.DOUBT)
            if r["about"] == table and db._unbraced(r["named"]) in want]
    if lost := want - {db._unbraced(r["named"]) for r in rows}:
        return {"dismissed": 0, "committed": False,
                "errors": [f"{table} {n}: nothing is doubted of it" for n in sorted(lost)]}
    got = db.withdraw(root, db.DOUBT, [db.row_name(root, db.DOUBT, r) for r in rows], "ed",
                      commit)
    return {"dismissed": got["withdrawn"], "errors": got["errors"],
            "committed": got["committed"]}


def suggested(table: str, said: str) -> dict[str, str]:
    """What a doubt's answer would set, or nothing where it is no answer the table takes."""
    from .langs import LANGS
    from .rulings import BLOCK_KINDS, NOT_FOREIGN
    col, eq, val = said.partition("=")
    if not (eq and col.strip() in settable(table)):
        mine = [c for c in settable(table) if c != "note"]
        if len(mine) != 1 or not said:
            return {}
        col, val = mine[0], said
    col, val = col.strip(), val.strip()
    if (col == "kind" and val not in BLOCK_KINDS) or (
            col == "lang" and not {*val.split()} <= {*LANGS, NOT_FOREIGN}):
        return {}
    return {col: val}


def doubted(root: Path) -> list[dict]:
    """Each row something is doubted of, once: `{table, row, stands, said}`, `stands` the row
    itself or None and `said` the doubts of it."""
    out: dict[tuple, dict] = {}
    for r in db.stored(root, db.DOUBT):
        name = db._unbraced(r["named"])
        if (r["about"], name) not in out:
            out[r["about"], name] = {"table": r["about"], "row": name, "said": [], "stands": next(
                (x for x in db.stored(root, r["about"])
                 if db.row_name(root, r["about"], x) == name), None)}
        out[r["about"], name]["said"].append(r)
    return list(out.values())


def doubts(root: Path) -> list[dict]:
    """What is left for the editor, a row once: `{table, row, stands, by, said, at}`, `said`
    each answer somebody would give, with why."""
    from .evidence import Book, of
    from .names import keyed
    from .rounds import _places
    book, out = Book(root), []
    for q in doubted(root):
        row = q["stands"]
        out.append({
            "table": q["table"], "row": q["row"],
            "stands": {c: keyed(row[c], root) for c in db.TABLES[q["table"]].answer
                       if c != "seen" and row[c]} if row else {},
            "by": row["by"] if row else "", "review": row["review"] if row else "",
            "said": [{"answer": keyed(r["answer"], root), "why": keyed(r["note"], root),
                      "by": r["by"]} for r in q["said"]],
            "at": [keyed(s, root) for s in _places(root, book, db.DOUBT, q["said"][0], of)
                   if not s.startswith("the row stands")]})
    return out
