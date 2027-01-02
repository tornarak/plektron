"""An agent's batch of entries: what it is handed, what it files, and what a coordinator
says of it.

It answers the two questions the text asks about names (`questions.KINDS`: `no_entry`,
`which_entry`), in one file: new entries, spellings of old and new ones, and rows of the
rulings database for a name that needs no entry or means one of several on its line. The file
goes in whole or not at all, under the lock every write to the database takes, so any number
of agents may file at once.
"""
from __future__ import annotations

import json
import re
import textwrap
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from difflib import get_close_matches
from pathlib import Path

from . import entities as E
from . import rulings_db as db
from . import russian
from .atomic import write_atomic
from .entity_file import EntryFile
from .layout import stem
from .names import expand, key_of, keyed, stored

#: The two tables of a batch file that are the store's, and the columns each may have.
ENTRY = ("entry", "name", "within", "part_of", "authority", "description")
SPELLING = ("entry", "spelling", "auto", "note")
#: A line is shown with this many either side of it, by how many there are of the name.
_NEAR = ((4, 2), (12, 1))
#: And no more than this many lines, so that a batch is read whole. A name with more is not
#: one an agent may set to link by rule.
LINES = 150
#: How much of two words is the same, from which they may be one name.
_ALIKE = 0.88
_AUTO = {scope: said for said, scope in E.AUTO_VALUES.items()}
_LATIN = re.compile(r"[A-ZÆŒ][a-zæœë.]+ [a-zæœëäöü]+")


# --- what an agent is handed ------------------------------------------------------------

def lines_of(root: Path, forms: Iterable[str]) -> dict[str, list[tuple[str, str]]]:
    """`{form: [(page, line)]}`: every line a rule would link each form on, were it an entry's
    spelling. Inside a longer name some entry has already is not one."""
    from .unlisted import _blocks
    forms = set(forms)
    # A name can only take a line from another if a word of theirs begins alike, whatever
    # case it is in: the rest of the store is not worth a pattern of its own.
    near = {b for f in forms for b in _begins(f)}
    idx = {f: cs for f, cs in E.alias_index(E.load(root)).items()
           if not near.isdisjoint(_begins(f))} | {f: [{
        "id": f, "lang": "ru" if _russian(f) else "", "auto": True, "scope": "",
        "approved": True, "word": "", "lead": ""}] for f in forms}
    out: dict[str, dict] = {f: {} for f in forms}
    made = E.matcher(idx)
    for b in _blocks(root):
        for h in E.match(b.text, idx, made):
            for f in forms.intersection(h["ids"]):
                out[f][b.ref, b.line(h["start"])] = None
    return {f: list(at) for f, at in out.items()}


def _begins(form: str) -> set[str]:
    return {w[:2].casefold() for w in re.split(r"[ -]+", form) if w}


def _russian(form: str) -> bool:
    return all(russian.is_prose(w) for w in re.split(r"[ -]", form))


def _names(r: dict) -> list[str]:
    return [r["form"], *filter(None, r.get("spellings", "").split(" · "))]


def handed(root: Path, kind: str, rows: list[dict]) -> list[dict]:
    """The questions as an agent is handed them: each name with every line it stands on, what
    the dictionary says it is, and the entries it may belong to."""
    from .evidence import Book
    from .rulings import gloss_line, headword, languages, meaning
    book, store = Book(root), E.load(root)
    at = lines_of(root, [f for r in rows for f in _names(r)]) if kind == "no_entry" else {}
    langs, likely = languages(root), Likely(root) if kind == "no_entry" else None

    def shown(line: str, by: int = 2) -> dict:
        from .refs import ref_of_line
        return {"page": ref_of_line(line), "line": line,
                "text": keyed(book.round(line, by), root)}
    out = []
    for r in rows:
        if kind == "which_entry":
            out.append({"line": r["line"], "name": keyed(r["form"], root),
                        "text": shown(r["line"])["text"],
                        "may_be": [_glance(store[i], root) for i in r["entries"].split() if i in store]})
            continue
        names, said = _names(r), likely.said
        lines = list(dict.fromkeys(ln for f in names for _, ln in at[f]))
        by = next((n for most, n in _NEAR if len(lines) <= most), 0)
        head = next((headword(said, f) for f in names if f in said), "")
        out.append({
            "name": keyed(r["form"], root), "spellings": [keyed(f, root) for f in names[1:]],
            "language": next((langs[f][0] for f in names if f in langs), ""),
            "means": keyed(gloss_line(said, m), root)
                     if head and (m := meaning(said, head)) else "",
            "elsewhere": [f"{x['same_as'].partition(':')[0]}: {keyed(x['form'], root)} "
                          f"{keyed(x['means'], root)}".strip()
                          for x in likely.elsewhere(names)],
            "may_be": [_glance(store[i], root) for i in likely.of(names, r["entries"])],
            "lines": [shown(ln, by) for ln in lines[:LINES]], "more": len(lines[LINES:])})
    return out


class Likely:
    """The entries a name may belong to, for whoever is asked: those the finder saw it in,
    one that has another book's word for it, and those whose names are much like it."""

    def __init__(self, root: Path):
        from .rulings import dictionary
        self.root, self.store = root, E.load(root)
        self.said, self.near, self.theirs = dictionary(root), _Near(self.store), _by_spelling(root)

    def elsewhere(self, names: list[str]) -> list[dict]:
        """The words of another book that these are, by one mark for one."""
        from .questions import elsewhere
        return [x for f in names if f in self.said for x in elsewhere(self.root, f)
                if x["how"] == "exact"]

    def of(self, names: list[str], known: str = "") -> list[str]:
        ids = [*known.split(), *(i for x in self.elsewhere(names) for i in self.theirs.get(
            x["form"], ())), *self.near.to(names)]
        return [i for i in dict.fromkeys(ids) if i in self.store]


def _by_spelling(root: Path) -> dict[str, list[str]]:
    """`{form: entries}` over every book's spellings."""
    out = defaultdict(list)
    for p in E.ent_dir(root).glob("*/*.md"):
        if p.parent.name != E.DISAMBIG:
            rec = E.parse(p.read_text(encoding="utf-8"), where=str(p), root=root)
            for t in rec["aliases"]:
                out[t["form"]].append(rec["id"])
    return out


def _glance(rec: dict, root: Path) -> str:
    """An entry in one line: what it is called here and how its description opens."""
    forms = [t["form"] for t in rec["aliases"] if t["form"] != rec["canonical"]][:4]
    gloss = " ".join(rec["gloss"].split())
    return keyed(f"{rec['id']} — {rec['canonical']}" + (f" ({', '.join(forms)})" if forms else "")
                 + (f": {textwrap.shorten(gloss, 160, placeholder=' …')}"
                    if gloss not in ("", E.UNWRITTEN) else ""), root)


#: Letters no decomposition takes to a Latin one: the notation's, and Russian as the book's
#: own Latin spellings of Russian names have them.
_FOLD = str.maketrans({
    "ɪ": "i", "ᴇ": "e", "ʟ": "l", "ł": "l", "ŋ": "n", "ӈ": "n", "ӄ": "q", "ђ": "g", "ј": "y",
    **dict(zip("абвгдезиіклмнопрстуфхцыэѣ", "abvgdeziiklmnoprstufhcyee", strict=True)),
    "ж": "j", "ч": "ch", "ш": "sh", "щ": "sch", "ю": "yu", "я": "ya", "ъ": "", "ь": ""})


def fold(word: str) -> str:
    """A word's letters alone, one script for all of them, for likeness and nothing else."""
    s = unicodedata.normalize("NFD", word.casefold()).translate(_FOLD)
    return re.sub(r"ff$", "v", re.sub(r"[^a-z]", "", s))       # `Deshneff`, `Deshnev`


class _Near:
    """The entries whose names are much like another's: a question, never a link."""

    def __init__(self, store: dict):
        self.of = defaultdict(set)
        for i, rec in store.items():
            # A work is named by its author, never by a word of its title.
            called, _, title = rec["canonical"].partition(",")
            for w in re.split(r"[^\w\u0300-\u036f’'-]+", " ".join(
                    [called if i.startswith("source:") else f"{called} {title}",
                     rec["slug"].replace("-", " "),
                     *(t["form"] for t in rec["aliases"])])):
                if len(f := fold(w)) >= 4:
                    self.of[f].add(i)

    def to(self, names: list[str], most: int = 5) -> list[str]:
        """Those a name shares a word with, one that few entries have."""
        out: dict[str, None] = {}
        for w in (w for n in names for w in n.split()):
            if len(f := fold(w)) >= 4:
                for x in get_close_matches(f, self.of, 3, 0.8):
                    if len(self.of[x]) <= most:
                        out |= dict.fromkeys(sorted(self.of[x]))
        return list(out)


def together(rows: list[dict]) -> list[list[dict]]:
    """The questions in the groups one agent should see whole: names the dictionary ties, by
    one saying what the other is or by one meaning, and names that share a word few have, or
    have one spelled nearly alike."""
    from .unlisted import _key
    said, alike = defaultdict(list), defaultdict(list)
    for n, r in enumerate(rows):
        for f in _names(r):
            said["name", f].append(n)
            for w in f.split():
                if len(w) > 3 and w[0].isupper():
                    said["word", _key(w)].append(n)
                    alike[fold(w)].append(n)
        for i in r.get("entries", "").split():
            said["entry", i].append(n)
        for g in r.get("ties", ()):
            said["name", g].append(n)
        if g := r.get("means", ""):
            said["means", g.casefold()].append(n)
    for k in [k for k in alike if len(k) > 4]:
        for x in get_close_matches(k, alike, 4, _ALIKE):
            if x[0] == k[0] and len(alike[x]) + len(alike[k]) <= 5:
                said["alike", f"{k} {x}"] = alike[k] + alike[x]
    top = list(range(len(rows)))

    def find(n: int) -> int:
        while top[n] != n:
            n = top[n]
        return n
    for (what, _), ns in said.items():
        if what != "word" or len(ns) <= 5:
            for n in ns[1:]:
                top[find(n)] = find(ns[0])
    groups = defaultdict(list)
    for n, r in enumerate(rows):
        groups[find(n)].append(r)
    return list(groups.values())


def tied(root: Path, rows: list[dict]) -> list[dict]:
    """Each question with what the dictionary ties it by (`together`)."""
    from .rulings import dictionary, headword
    said = dictionary(root)
    asked = {f for r in rows for f in _names(r)}
    out = []
    for r in rows:
        m = next((said[h] for f in _names(r) if (h := headword(said, f)) in said), None)
        words = set(re.findall(r"[^\s,;:.()“”\"«»?!]+", m.description)) if m else set()
        out.append({**r, "ties": sorted(words & asked), "means": m.gloss if m else ""})
    return out


# --- what it files ----------------------------------------------------------------------

class Batch:
    """What a batch file asks of the store, tried on it before anything is written.

    `shown` is the forms whose every line the writer has seen, or None where nobody says: an
    agent's spelling may link by rule only if it is one of them. `unread` is those that are not."""

    def __init__(self, root: Path, paths: list[Path], reading: bool = False,
                 shown: set[str] | None = None):
        self.root, self.reading, self.shown = Path(root), reading, shown
        self.errors: list[str] = []
        self.entries, self.spellings, self.says = [], [], []
        for p in map(Path, paths):
            for cols, body in db._tables(p.read_text(encoding="utf-8")):
                self._table(p.name, cols, body)
        self.files: dict[Path, EntryFile | None] = {}
        self.made: list[str] = []
        self.added: list[tuple[str, str]] = []
        self.unread: list[str] = []

    def _table(self, name: str, cols: tuple[str, ...], body: list[list[str]]) -> None:
        if cols == db.VERDICTS:
            self.says += [dict(zip(cols, r, strict=False)) for r in body
                          if r[0] in ("entry", "spelling")]
            return
        if cols[:1] != ("entry",):
            return                                      # the database's
        kind = SPELLING if "spelling" in cols else ENTRY
        if odd := [c for c in cols if c not in kind]:
            self.errors.append(f"{name}: no column {', '.join(odd)}: it is {' | '.join(ENTRY)}"
                               f", or {' | '.join(SPELLING)}")
            return
        for r in body:
            if len(r) != len(cols):
                self.errors.append(f"{name}: {r[0]!r}: {len(r)} cells, not {len(cols)}")
            else:
                (self.spellings if kind is SPELLING else self.entries).append(
                    dict(zip(cols, r, strict=True)))

    def __bool__(self) -> bool:
        return bool(self.entries or self.spellings or self.says or self.errors)

    def _file(self, ident: str) -> EntryFile | None:
        if E.split_id(ident)[0] == E.DISAMBIG:
            raise ValueError(f"{ident}: a word's card is the editor's to write, not an entry: "
                             "give each spelling to the entry it means, or file one spelling "
                             "and leave a doubt for the other")
        p = E.path_for(ident, self.root)
        if p not in self.files:
            if not p.exists():
                return None
            self.files[p] = EntryFile.read(p.read_text(encoding="utf-8"))
        return self.files[p]

    def _form(self, cell: str, what: str) -> str:
        e = expand(cell, self.root)
        self.errors += [f"{what}: {w}" for w in e.refused]
        return e.text.strip()

    def _key(self, text: str) -> str:
        return stored(text, self.root, E.ENTDIR)

    def _row(self, e: EntryFile, form: str) -> tuple[list, list[str]] | None:
        """A spelling's row in the tables this book reads, and the table."""
        for name in (E.ALIASES, f"{E.ALIASES}: {stem(self.root)}"):
            for r in e.tables.get(name, ()):
                if r[0] == form or expand(r[0], self.root).text == form:
                    return e.tables[name], r
        return None

    def _theirs(self, e: EntryFile, r: list[str]) -> tuple[str, str]:
        return r[4] or e.marks[0], r[5] or e.marks[1]

    def put(self, by: str) -> None:
        """The batch as a change to the store's files, and why it may not be made."""
        marks = E.written_by(by) if not self.reading else (by, by)
        for r in self.entries:
            self._entry(r, marks)
        for r in self.spellings:
            self._spelling(r, marks)
        for v in self.says:
            self._said(v, by)
        self._printed()
        for ident in self.made:
            e = self._file(ident)
            if e is not None and not any(e.tables.values()):
                self.errors.append(f"{ident}: no spelling, so nothing leads to it: a row of "
                                   f"{' | '.join(SPELLING)}")
        would = {p: e and e.text() for p, e in self.files.items()}
        if would and not self.errors:
            try:
                self.errors += E.check(self.root, would=would)["errors"]
            except ValueError as err:
                self.errors.append(str(err))

    def _entry(self, r: dict, marks: tuple[str, str]) -> None:
        ident = r["entry"]
        try:
            e = self._file(ident)
        except ValueError as err:
            self.errors.append(str(err))
            return
        if (e is not None) != self.reading:
            self.errors.append(f"{ident}: no such entry to change" if self.reading else
                               f"{ident}: there already, by {e.marks[0]}: read it "
                               f"(`entity show {ident}`), and if it is the same thing leave "
                               "this row out and give it your spelling")
            return
        if e is None:
            e = EntryFile(ident, "", [("by", marks[0]), ("review", marks[1])], {E.ALIASES: []})
            e.rows(stem(self.root))
            self.files[E.path_for(ident, self.root)] = e
            self.made.append(ident)
        elif e.marks[1] == "ed":
            self.errors.append(f"{ident}: approved, so only the editor changes it")
            return
        else:
            e.mark(*marks)
        cells = {k: self._form(v, f"{ident}, {k}") for k, v in r.items() if k != "entry"}
        if name := cells.get("name"):
            e.name = self._key(name)
        elif not e.name:
            self.errors.append(f"{ident}: no name")
        for k in ("within", "part_of", "authority"):
            if k in cells:
                e.set(k.replace("_", "-"), cells[k])
        if "description" in cells:
            e.gloss = _filled(self._key(cells["description"])) or E.UNWRITTEN

    def _spelling(self, r: dict, marks: tuple[str, str]) -> None:
        ident = r["entry"]
        try:
            e = self._file(ident)
        except ValueError as err:
            self.errors.append(str(err))
            return
        form = self._form(r["spelling"], ident)
        what = f"{ident}: {keyed(form, self.root)}"
        if e is None:
            self.errors.append(f"{ident}: no such entry, here or in the batch")
            return
        auto, had = r.get("auto", "no").lower() or "no", self._row(e, form)
        if auto not in E.AUTO_VALUES or auto == E.UNPRINTED:     # a batch is what a book prints
            self.errors.append(f"{what}: auto {auto!r}: `yes`, `once` or `no`")
        if had and not self.reading:
            self.errors.append(f"{what}: listed there already")
            return
        if auto != "no" and self.shown is not None and form not in self.shown:
            self.unread.append(form)
        note = self._key(self._form(r.get("note", ""), what))
        if had:
            if self._theirs(e, had[1])[1] == "ed":
                self.errors.append(f"{what}: approved, so only the editor changes it")
                return
            had[1][2:] = [auto, note, *(("", "") if marks == e.marks else marks)]
        else:
            e.add(self._key(form), stem(self.root), marks, self.language(form), auto, note)
        self.added.append((ident, form))

    def language(self, form: str) -> str:
        """The one language a spelling is ruled to be in, or is on its face; else unstated."""
        from .langs import is_known
        from .rulings import languages
        ruled = languages(self.root).get(form, ("",))[0]
        if ruled:
            return ruled if is_known(ruled) else ""
        return "ru" if _russian(form) else "la" if _LATIN.fullmatch(form) and any(
            i.startswith("taxon:") for i in self.made) else ""

    def _said(self, v: dict, by: str) -> None:
        """A coordinator's `right` or `drop` of a row as it stands."""
        ident, _, spelling = v["row"].partition("/")
        what = f"{v['table']} {v['row']}"
        try:
            e = self._file(ident)
        except ValueError as err:
            self.errors.append(str(err))
            return
        form = self._form(spelling if "{" in spelling or not spelling else
                          _braced(spelling, self.root), what) if v["table"] == "spelling" else ""
        had = self._row(e, form) if e and form else None
        if e is None or (form and had is None):
            self.errors.append(f"{what}: no such {v['table']}")
            return
        wrote, read = self._theirs(e, had[1]) if had else e.marks
        if v.get("says") not in ("right", "drop"):
            self.errors.append(f"{what}: says {v.get('says', '')!r}, not `right` or `drop`; a "
                               "change is a row in a table of its own")
        elif read == "ed":
            self.errors.append(f"{what}: approved, so it is the editor's")
        elif v["says"] == "right" and wrote == by:
            self.errors.append(f"{what}: {by} wrote it, so somebody else reads it")
        elif v["says"] == "right":
            if had:
                had[1][4:] = wrote, by
            else:
                e.read_by(by, stem(self.root),
                          lambda who, was: was == db.UNREAD and who != by)
        elif had:
            had[0].remove(had[1])
        elif why := E.pointing(ident, self.root):
            self.errors.append(f"{what}: {'; '.join(why[:5])} point{'s' * (len(why) == 1)} to it")
        else:
            self.files[E.path_for(ident, self.root)] = None

    def _printed(self) -> None:
        if self.errors or not self.added:
            return
        at = lines_of(self.root, {f for _, f in self.added})
        self.errors += [f"{i}: the book prints {keyed(f, self.root)} on no line of its own"
                        for i, f in self.added if not at[f]]

    def also(self) -> list[dict]:
        """The spellings another entry has too: the same thing under two names, or two."""
        idx = E.alias_index(E.load(self.root))
        return [{"spelling": keyed(f, self.root), "entry": i, "also": " ".join(sorted(others))}
                for i, f in self.added
                if (others := {c["id"] for c in idx.get(f, ())} - {i})]

    def alike(self, given: dict | None) -> list[dict]:
        """For each entry made here, those there already that are much like it by name and
        that its writer was not told of: another may have written one of them meanwhile."""
        told = json.dumps(given["questions"], ensure_ascii=False) if given else ""
        near, forms = _Near(E.load(self.root)), defaultdict(list)
        for i, f in self.added:
            forms[i].append(f)
        return [{"entry": i, "like": " ".join(like)} for i in self.made
                if (like := [x for x in near.to([self._file(i).name, *forms[i]])
                             if x not in self.made and f"{x} " not in told])]

    def write(self) -> dict[Path, str | None]:
        """The files as they were, for `undo`."""
        was = {p: p.read_text(encoding="utf-8") if p.exists() else None for p in self.files}
        _lay({p: e and e.text() for p, e in self.files.items()})
        return was


def _lay(files: dict[Path, str | None]) -> None:
    for p, text in files.items():
        if text is None:
            p.unlink(missing_ok=True)
        else:
            write_atomic(p, text)


def _braced(name: str, root: Path) -> str:
    """A spelling as a row is named by: a native one's key, bare."""
    return f"{{{name}}}" if expand(name, root).refused else name


def _filled(text: str) -> str:
    """Prose at the store's measure, no `{key}` broken over a line."""
    text = re.sub(r"\{[^}]*\}", lambda m: m[0].replace(" ", "\0"), " ".join(text.split()))
    return textwrap.fill(text, 90, break_long_words=False,
                         break_on_hyphens=False).replace("\0", " ")


def file(root: Path, paths: list[Path], by: str, round_: str = "", commit: bool = False) -> dict:
    """An agent's batch, whole or not at all: its entries and spellings into the store, the
    rest of it into the rulings database."""
    from .rounds import batch_of, came_back, folder
    given = batch_of(root, round_, paths) if round_ else None
    kept = given and folder(root, round_) / "shown" / given["id"]
    shown = None if given is None else {
        *(json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else ()),
        *(expand(n, root).text for q in given["questions"].get("no_entry", ())
          if not q["more"] for n in (q["name"], *q["spellings"]))}
    rows, errors = db.parse(root, paths, but="entry")
    with db._alone(root):
        b = Batch(root, paths, shown=shown)
        b.put(by)
        errors += b.errors
        read = _lines_to_read(root, b.unread)
        errors += [f"{keyed(f, root)}: {len(ls)} lines are too many to read: `no`, or leave it "
                   "out" for f, ls in read.items() if len(ls) > LINES]
        if commit:
            errors += [f"{keyed(f, root)}: your batch did not show it. Run this without --commit "
                       "and read its lines, then file it" for f in read]
        elif read:
            kept.parent.mkdir(exist_ok=True)
            kept.write_text(json.dumps(sorted({*shown, *read}), ensure_ascii=False) + "\n",
                            encoding="utf-8")
        rep = {"new": 0, "same": 0}
        if rows:
            rep = db.write(root, rows, by, round_, commit=False, known=b.made)
            errors += rep["errors"]
        done = commit and not errors
        also, alike = [], []
        if done:
            was = b.write()
            try:
                # These read the whole store again, and a file it cannot read is put back.
                also, alike = b.also(), b.alike(given)
                with db.one_save(root) as save:
                    if by == "ed":
                        save.wrote(*was)
                    if rows and (late := db.write(root, rows, by, round_)["errors"]):
                        raise db.DbError("; ".join(late))
                if round_:
                    came_back(root, round_, paths, {"entries": b.made, "spellings": b.added})
            except BaseException:
                _lay(was)
                raise
        else:
            also, alike = b.also(), b.alike(given)
    return {"entries": len(b.made), "spellings": len(b.added), "rulings": rep["new"],
            "there_already": rep["same"], "committed": bool(done), "also": also,
            "alike": alike, "errors": errors,
            "read": [{"spelling": keyed(f, root), **x} for f, ls in read.items()
                     if len(ls) <= LINES for x in ls]}


def _lines_to_read(root: Path, forms: list[str]) -> dict[str, list[dict]]:
    """`{spelling: every line it stands on}`, for a writer who was not handed them."""
    if not forms:
        return {}
    from .evidence import Book
    book, at = Book(root), lines_of(root, forms)
    return {f: [{"page": ref, "line": line, "text": keyed(book.round(line), root)}
                for ref, line in at[f]] for f in dict.fromkeys(forms) if at[f]}


def by_hand(root: Path, form: str, given: dict[str, str]) -> list[str]:
    """The editor's answer to a name no entry covers: `entry` the one it belongs to, there
    already or made now with the `name`, `inside` and `description` given, and how its lines
    link (`auto`, everywhere where unsaid). Returns why not, or nothing once it is in."""
    from .entity_edit import lock
    ident = given.get("entry", "").strip()
    if not ident:
        return ["which entry? `class:slug`, one that is there or a new one"]
    with lock(root):
        b = Batch(root, [])
        try:
            there = E.path_for(ident, root).exists()
        except ValueError as e:
            return [str(e)]
        more = {k: given[k] for k in ("name", "inside", "description") if given.get(k)}
        if there and more:
            return [f"{ident} is there already: its {', '.join(more)} is changed on its card"]
        if not there:
            inside = "within" if E.split_id(ident)[0] in E.GEO_CLASSES else "part_of"
            b.entries = [{"entry": ident, "name": key_text(more.get("name") or form, root),
                          inside: more.get("inside", ""),
                          "description": key_text(more.get("description", ""), root)}]
        b.spellings = [{"entry": ident, "spelling": key_text(form, root),
                        "auto": given.get("auto") or "yes", "note": key_text(given.get("note", ""), root)}]
        b.put("ed")
        if not b.errors:
            with db.one_save(root) as save:
                b.write()
                save.wrote(E.path_for(ident, root))
        return b.errors


def key_text(text: str, root: Path) -> str:
    """Words the editor typed in their own letters, each rare form as its key."""
    return stored(text, root, E.ENTDIR)


# --- what a coordinator reads -----------------------------------------------------------

def unread(root: Path, round_: str = "") -> list[tuple[str, str, dict]]:
    """`(entry or spelling, id, record)` for each nobody has read who did not write it: a
    round's, or all there are. An entry's own spellings are read with it."""
    from .rounds import filed
    store = E.load(root)
    mine = filed(root, round_) if round_ else None
    out = []
    for i, rec in sorted(store.items()):
        new = rec["review"] == db.UNREAD
        if new and (mine is None or i in mine["entries"]):
            out.append(("entry", i, rec))
        else:
            out += [("spelling", i, {**t, "entry": rec}) for t in rec["aliases"]
                    if not t["of"] and t["review"] == db.UNREAD and (mine is None or [i, t["form"]] in mine["spellings"])]
    return out


def to_read(root: Path, rows: list[tuple[str, str, dict]]) -> list[dict]:
    """Those rows as a coordinator is handed them, each with lines its spellings stand on."""
    from .evidence import Book
    if not rows:
        return []
    book, idx = Book(root), E.alias_index(E.load(root))
    forms = {(k, i, r.get("form", "")): [r["form"]] if k == "spelling" else
             [t["form"] for t in r["aliases"]] for k, i, r in rows}
    at = lines_of(root, {f for fs in forms.values() for f in fs})
    out = []
    for k, i, r in rows:
        fs = forms[k, i, r.get("form", "")]
        also = sorted({c["id"] for f in fs for c in idx.get(f, ())} - {i})
        lines = list(dict.fromkeys(x for f in fs for x in at[f]))
        what = {"spellings": [f"{keyed(t['form'], root)}: {_AUTO[t['scope']]}"
                              for t in r["aliases"]],
                "name": keyed(r["canonical"], root), "within": r["within"],
                "part_of": r["part_of"], "authority": r["authority"],
                "description": keyed(r["gloss"], root)} if k == "entry" else {
                    "auto": _AUTO[r["scope"]],
                    "of": _glance(r["entry"], root)}
        out.append({"table": k, "row": i if k == "entry" else
                    f"{i}/{key_of(r['form'], root) or r['form']}", **what,
                    "note": keyed(r.get("note", ""), root), "by": r["by"],
                    "look": f"{', '.join(also)} has a spelling of it too" if also else "",
                    "lines": len(lines),
                    "at": [f"{ref}: {keyed(book.round(ln), root)}" for ref, ln in lines[:8]]})
    return out


def read_over(root: Path, by: str, paths: list[Path], commit: bool = False) -> dict:
    """What a coordinator says of entries and spellings: each `right` or `drop`, and each in
    a table of the store's changed to that. The caller holds the lock."""
    b = Batch(root, paths, reading=True)
    b.put(by)
    if commit and not b.errors:
        b.write()
    says = [v.get("says") for v in b.says]
    return {"right": says.count("right"), "dropped": says.count("drop"),
            "changed": len(b.entries) + len(b.spellings), "errors": b.errors}
