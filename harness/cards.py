"""The questions of a book as `ruling edit` puts them, one card each: what is asked, the
places in the book that decide it, what stands and what the agents would say, the answers
that are one press, and boxes for the rest. Every answer is `answers.answer`'s to write.

A card names its row, never its place in a list, so an answer cannot land on another word.
"""
from __future__ import annotations

import re
from pathlib import Path
from threading import Condition, Lock, Thread

from . import questions as Q
from . import rulings_db as db
from .answers import doubted, settable, suggested
from .evidence import MOST, Book
from .refs import ref_of_line

#: The first list: what somebody already has an answer to, or a disagreement about.
DOUBT = "doubt"
#: The lists in the order they are put, and what each is called.
LISTS = {DOUBT: "doubts", "word": "words", "band": "blocks", "page_join": "page turns",
         "note_runover": "notes running over", "compound": "part-native words",
         "hyphen": "hyphens", "which_entry": "names that mean several things",
         "no_entry": "names with no entry", "spelling": "odd spellings",
         "picture_text": "pictures"}
_KINDS = {"p": "paragraph", "quote": "quotation", "paraphrase": "another author, in his words",
          "heading": "heading", "title": "title of the text", "attribution": "who told it"}
_TURNS = {"continues": "runs straight on", "resumes": "runs on, at a new paragraph or item",
          "fresh": "nothing runs on"}
_HYPHENS = {"close": "no hyphen", "keep": "with its hyphen"}
#: What each box is called.
BOXES = {"lang": "language", "word": "a spelling or form of", "tags": "tags",
         "same_as": "the same word in another book", "gloss": "the book's words for it",
         "description": "what it is", "remark": "a longer note, for its card", "corrected": "should be",
         "entity": "entry", "entry": "its entry", "auto": "links", "name": "a new one is called",
         "inside": "inside, or part of",
         "part": "not native", "says": "the note", "number": "figure", "pattern": "pattern",
         "alt": "what it shows", "longer": "all of it, for a diagram"}
#: How the lines of a new spelling link (`entities.AUTO_VALUES`).
_LINKS = {"yes": "everywhere", "once": "once a page", "no": "ask on each line"}
#: What a dictionary row holds where the book says nothing of its word.
SILENT = "the book does not say what it means"


class Sitting:
    """One run of the screen: its questions, each there as soon as it has been asked."""

    def __init__(self, root: Path, refs: list[str], kinds: tuple[str, ...]):
        self.root, self.refs = Path(root), refs
        self.kinds = tuple(k for k in LISTS if k in kinds)
        self.lists: dict[str, list[dict]] = {}
        self.whole = {DOUBT} & {*self.kinds}
        self.failed = ""
        self._said = Condition()
        self._reading = Lock()
        self._book: Book | None = None
        if DOUBT in self.kinds:
            pages = {*refs}
            self.lists[DOUBT] = [q for q in doubted(self.root) if not pages
                                 or not (at := _page_of(q)) or at in pages]
        Thread(target=self._ask, daemon=True).start()

    def _ask(self) -> None:
        # What somebody doubts is asked in that list and not again in another.
        taken = {(q["table"], q["row"]) for q in self.lists.get(DOUBT, ())}
        words = {row for t, row in taken if t in ("language", "dictionary")}
        try:
            if "picture_text" in self.kinds:
                self._undecided()
            for kind, rows in Q.arriving(self.root, self.refs or Q.pages(self.root),
                                         tuple(k for k in self.kinds if k != DOUBT)):
                table = Q.KINDS[kind].table
                with self._said:
                    here = self.lists.setdefault(kind, [])
                    if rows is None:
                        self.whole |= {kind}
                    here += [
                        {"table": table, "row": r["row"], "asked": r, "said": [], "stands": None}
                        for r in rows or () if (table, r["row"]) not in taken
                        and not (kind == "word" and r["row"] in words)]
                    self._said.notify_all()
        except Exception as e:                        # said on the screen, which stays up
            with self._said:
                self.failed = f"{type(e).__name__}: {e}"
                self._said.notify_all()

    def _undecided(self) -> None:
        """What a model says a picture shows, which nothing on the page marks as a model's, is
        put to the editor along with the pictures nobody has described."""
        rows = [{"table": "picture_text", "row": r["picture"], "asked": None, "said": [],
                 "stands": r} for r in db.stored(self.root, "picture_text")
                if r["review"] != "ed"
                and (not self.refs or _page_of({"row": r["picture"]}) in self.refs)]
        with self._said:
            self.lists.setdefault("picture_text", []).extend(rows)
            self._said.notify_all()

    def counts(self, known: str = "", wait: float = 25) -> dict:
        """How many questions each list has, once there is more to say than `known`, which is
        the `mark` of the last answer."""
        def mark() -> str:
            return " ".join(f"{k}:{len(self.lists.get(k, ()))}{'.' * (k in self.whole)}"
                            for k in self.kinds)
        with self._said:
            self._said.wait_for(lambda: self.failed or mark() != known
                                or len(self.whole) == len(self.kinds), wait)
            return {"counts": {k: len(v) for k, v in self.lists.items()},
                    "open": {k: self.open(k) for k in self.lists},
                    "whole": sorted(self.whole), "mark": mark(), "failed": self.failed,
                    "done": bool(self.failed) or len(self.whole) == len(self.kinds)}

    def cards(self, kind: str, start: int, most: int) -> list[dict]:
        """The next cards of a list still open, from its `start`th question."""
        out = []
        with self._reading:
            self._book = self._book or Book(self.root)
            for n, q in enumerate(self.lists.get(kind, ())[start:], start):
                if len(out) == most:
                    break
                if not q.get("done"):
                    out.append({"n": n, "kind": kind, **card(self._book, kind, q)})
        return out

    def answered(self, kind: str, table: str, row: str) -> None:
        """Take a question off its list: by what it is about, since the page may be of an
        earlier run, whose lists were in another order or are not asked again yet."""
        for q in self.lists.get(kind, ()):
            if (q["table"], q["row"]) == (table, row):
                q["done"] = True

    def open(self, kind: str) -> int:
        return sum(not q.get("done") for q in self.lists.get(kind, ()))


def _page_of(q: dict) -> str:
    """The page a row is about, where it is about one."""
    if m := re.match(r"fig:.+-(\d+-\d{3})/", q["row"]):
        return m[1]
    first = q["row"].split("/")[0]
    return ref_of_line(first) or (first if re.fullmatch(r"\d+-\d{3}", first) else "")


def card(book: Book, kind: str, q: dict) -> dict:
    """One question, whole. `q` is `{table, row, stands, said}`, and `asked` the open question
    where it is one."""
    root, table = book.root, q["table"]
    row, why = q["stands"], ""
    if row is None:
        try:
            row = db.of_name(root, table, q["row"])
        except ValueError as e:                      # a doubt about what the text has lost
            why = str(e)
    out = {"table": table, "row": q["row"], "asks": "", "form": "", "ref": "", "line": "",
           "places": [], "strips": [], "facts": [], "choices": [], "boxes": [], "forms": [],
           "stands": _stands(q["stands"]), "note": (q["stands"] or {}).get("note", ""),
           "said": [{"by": r["by"], "answer": r["answer"], "why": r["note"],
                     "set": suggested(table, r["answer"])} for r in q["said"]]}
    for s in out["said"]:
        s["called"] = _called(*next(iter(s["set"].items()))) if s["set"] else ""
    if q["stands"]:
        out["choices"].append({"label": "right as it stands", "table": table, "set": {}})
    out["choices"] += [{"label": _called(*next(iter(s["set"].items()))), "table": table,
                        "set": s["set"]} for s in out["said"] if s["set"]]
    if row is None:
        out["form"], out["asks"] = q["row"], f"nothing to rule on: {why}"
    else:
        _ABOUT.get(table, _other)(book, table, row, q.get("asked"), out)
    seen: list[dict] = []
    for c in out["choices"]:                         # an agent's answer is offered once
        if (c["table"], c["set"]) not in [(x["table"], x["set"]) for x in seen]:
            seen.append(c)
    out["choices"] = seen
    if out["ref"] and out["line"]:
        out["at"] = next((r["index"] for r in book.lines(out["ref"])
                          if r.get("line_id") == out["line"]), "")
    return out


def _called(col: str, value: str) -> str:
    """An answer in words."""
    from .langs import LANGS
    if col == "lang":
        return ", ".join(LANGS.get(c, c).split(" (")[0] for c in value.split())
    return {"kind": _KINDS, "ruling": _TURNS | _HYPHENS}.get(col, {}).get(value, value)


def _stands(row: dict | None) -> dict | None:
    if row is None:
        return None
    return {"cells": [(BOXES.get(c, c), row[c]) for c in settable_of(row) if row[c]],
            "by": row["by"], "review": row["review"]}


def settable_of(row: dict) -> list[str]:
    return [c for c in row if c not in ("book", "by", "review", "seen", "note", "form", "line",
                                        "first", "last", "second", "page", "printed", "box",
                                        "src", "after", "kind", "name", "picture") or (
                                            c == "kind" and "first" in row)]


def _boxes(table: str, row: dict, cols: tuple[str, ...]) -> list[dict]:
    return [{"table": table, "col": c, "label": BOXES.get(c, c), "value": row.get(c) or ""}
            for c in cols]


def _fills(root: Path) -> list[dict]:
    """The languages to tick into a language's box, several where the book gives a word to
    each. Ticking only fills the box: the meaning is still to be said."""
    from .layout import native_langs
    from .rulings import NOT_FOREIGN, UNDETERMINED
    alone = (NOT_FOREIGN, UNDETERMINED)
    return [{"value": c, "label": _called("lang", c), "alone": c in alone}
            for c in (*sorted(native_langs(root)), *alone)]


#: What a form is most often of its word, whatever the book.
_COMMON = ("diminutive", "possessive", "plural")


def _tags(root: Path) -> list[dict]:
    """The tags to tick: the common ones and those the book's dictionary has a use for. Any
    other is typed (`harness/tags.py`)."""
    from .tags import TAGS
    used = {*_COMMON, *(t for r in db.stored(root, "dictionary") for t in r["tags"].split())}
    return [{"value": t, "label": f"#{t}", "alone": False} for t in TAGS if t in used]


def _split(text: str, form: str) -> list[str]:
    """A passage with the form in it, every other piece the form."""
    return re.split(f"({re.escape(form)})", text) if form else [text]


def _place(ref: str, text: str, form: str = "", line: int | str = "", label: str = "") -> dict:
    return {"ref": ref, "line": line, "parts": _split(text, form), "label": label}


def _standing(book: Book, form: str) -> list[dict]:
    return [{"ref": h["page"], "line": h["line"], "parts": h["parts"], "label": ""}
            for h in book.standing(form)]


# --- each table's own -----------------------------------------------------------------------

def _word(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    """A word's language and its meaning, in two tables and one card."""
    root, form = book.root, row["form"]
    lang = next((r for r in db.stored(root, "language") if r["form"] == form), None)
    means = next((r for r in db.stored(root, "dictionary") if r["form"] == form), None)
    out["form"] = form
    out["asks"] = ("what language is it in?" if out["said"] and table == "language" else
                   "what language is it in, and what does it mean?" if not lang else
                   "what does it mean?" if out["said"] or not means else "a second look")
    if asked:
        said, broken = {}, {}
        for o in asked["occurrences"]:
            ref = ref_of_line(o["line"])
            at = next((r["index"] for r in book.lines(ref) if r.get("line_id") == o["line"]),
                      "") if not o["line"].startswith("fig:") else ""
            here = _place(ref, o["text"], o["spelling"], at,
                          "" if o["spelling"] == form else o["spelling"])
            if here not in out["places"]:            # twice on one line
                out["places"].append(here)
            if "- / " in o["text"] and ref not in broken:
                broken[ref] = book.broken(ref)
            said |= dict.fromkeys(o["said"].items(), ref)
        out["facts"] += [f"{ref}, its reader: {f} {v}" for (f, v), ref in said.items()]
        out["broken"] = {k: v for words in broken.values() for k, v in words.items()
                         if any(k in o["text"] for o in asked["occurrences"])}
        out["ref"], out["line"] = ref_of_line(asked["occurrences"][0]["line"]), \
            asked["occurrences"][0]["line"]
    else:
        out["places"] = _standing(book, form)
        out["ref"] = out["places"][0]["ref"] if out["places"] else ""
        out["at"] = out["places"][0]["line"] if out["places"] else ""
    # Asked on some pages, its places are those pages' alone.
    out["forms"] = [form] if asked or len(out["places"]) == MOST else []
    spelt = asked["spellings"] if asked and "spellings" in asked else [form]
    out["called"] = book.called(*spelt)
    out["phrases"] = book.phrases(*spelt)
    out["fills"] = {"lang": _fills(root), "tags": _tags(root), "same_as": [
        {"value": Q.named_there(x["same_as"], root), "alone": True,
         "label": f"{x['form']} {x['means']}"} for x in Q.elsewhere(root, form)]}
    out["boxes"] = [*_boxes("language", lang or {}, ("lang",)),
                    *_boxes("dictionary", means or {},
                            ("word", "tags", *(("same_as",) if len(db.books(root)) > 1 else ()),
                             "gloss", "description", "remark"))]
    for b in out["boxes"]:
        if b["col"] == "same_as":
            b["value"] = Q.named_there(b["value"], root)
    out["name"] = db.row_name(root, "language", {"form": form})
    for b in out["boxes"]:
        b["row"] = out["name"]
    if not means:
        out["choices"].append({"label": SILENT, "table": "dictionary", "row": out["name"],
                               "set": {"note": SILENT}})


def _here(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    """A row about one line: a language on it, a misprint, what a form there names."""
    ref, line = ref_of_line(row["line"]), row["line"]
    form = row.get("form") or row.get("printed") or ""
    out |= {"form": form, "ref": ref, "line": line, "forms": [form],
            "places": [_place(ref, book.round(line), form)]}
    out["asks"] = {"language_here": "what language is it in on this line?",
                   "misprint": "a misprint?", "entity_link": "which does it mean here?",
                   "as_printed": "is this what the book prints?"}.get(table, "")
    if not line.startswith("fig:"):
        out["strips"] = [f"{line}/{line}"]
    out["boxes"] = _boxes(table, out_row(row), tuple(c for c in settable(table) if c != "note"))
    if table == "language_here":
        out["fills"] = {"lang": _fills(book.root)}
    if table == "misprint" and row.get("corrected"):
        out["forms"].append(row["corrected"])


def _named(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    """Which entry a name means: on one line, or, with no line, the entry it should have,
    which is the store's to be told and not a ruling's (`entity_batch.by_hand`)."""
    from . import entities as E
    from .entity_batch import Likely, _names
    from .names import keyed
    root = book.root
    if row["line"]:
        _here(book, table, row, asked, out)
        store = E.load(root)
        ids = asked["entries"].split() if asked else [
            c["id"] for c in E.alias_index(store).get(row["form"], ())]
        out["entries"] = [_entry(store[i]) for i in dict.fromkeys(ids) if i in store]
        out["choices"] += [
            *({"label": e["name"], "table": table, "set": {"entity": e["id"]}}
              for e in out["entries"]),
            {"label": "none of them", "table": table, "set": {"entity": "none"}}]
        return
    form = row["form"]
    names = _names(asked) if asked else [form]
    out["places"] = [p for f in names for p in _standing(book, f)]
    likely = Likely(root)
    out |= {"form": form, "asks": "what is it?", "forms": [form] if len(out["places"]) >= MOST
            else [], "ref": out["places"][0]["ref"] if out["places"] else "",
            "at": out["places"][0]["line"] if out["places"] else "",
            "entries": [_entry(likely.store[i]) for i in likely.of(
                names, asked["entries"] if asked else "")]}
    from .rulings import gloss_line, headword, meaning
    if head := next((headword(likely.said, f) for f in names if f in likely.said), ""):
        if m := meaning(likely.said, head):
            out["facts"].append(f"The dictionary has it as {head}: {gloss_line(likely.said, m)}")
    out["facts"] += [f"In another book, {x['form']}: {x['means']}"
                     for x in likely.elsewhere(names)]
    out["choices"] += [*({"label": e["name"], "table": "entry", "set": {"entry": e["id"]}}
                         for e in out["entries"]),
                       {"label": "it needs no entry", "table": table, "set": {"entity": "none"}}]
    out["boxes"] = _boxes("entry", {"auto": "yes"}, ("entry", "auto", "name", "inside",
                                                     "description"))
    for b in out["boxes"]:
        b["row"] = keyed(form, root)
    for c in out["choices"]:
        if c["table"] == "entry":
            c["row"] = keyed(form, root)
    out["fills"] = {"auto": [{"value": v, "label": s, "alone": True} for v, s in _LINKS.items()]}


def _entry(rec: dict) -> dict:
    """An entry as a question shows it: its name with its class, and how it opens."""
    import textwrap
    gloss = " ".join(re.sub(r"\[\[[a-z]+:([^\]]+)\]\]|\*", r"\1", rec["gloss"]).split())
    return {"id": rec["id"], "name": f"{rec['canonical']} ({rec['class']})",
            "is": "" if gloss == "(unwritten)" else textwrap.shorten(gloss, 200, placeholder=" …")}


def out_row(row: dict) -> dict:
    return {k: v or "" for k, v in row.items()}


def _spelling(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    if row.get("line"):
        _here(book, table, row, asked, out)
        out["choices"] = out["choices"] or [
            {"label": "yes, so here", "table": table, "set": {}}]
        return
    form = row["form"]
    places = _standing(book, form)
    out |= {"form": form, "asks": "no dictionary has it. Is it what the book prints?",
            "places": places, "ref": places[0]["ref"] if places else "",
            "at": places[0]["line"] if places else ""}
    out["choices"] = out["choices"] or [
        {"label": "yes, wherever it stands", "table": table, "set": {}}]
    if asked and asked["count"] == 1:
        out["boxes"] = [{"table": "misprint", "col": "corrected", "label": "a misprint for",
                         "value": "", "row": f"{asked['ref']}/{form}"}]


def _band(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    ref = ref_of_line(row["first"])
    lines = book.lines(ref)
    ids = [r.get("line_id") for r in lines]
    if row["first"] in ids and row["last"] in ids:
        a, z = ids.index(row["first"]), ids.index(row["last"]) + 1
        out["places"] = [_place(ref, (r["text"] or "").strip(), "", r["index"])
                         for r in lines[a:z]]
        out["strips"] = [f"{row['first']}/{row['last']}"]
    out |= {"asks": "what is this block?", "ref": ref, "line": row["first"], "lines": True}
    out["choices"] += [{"label": v, "table": table, "set": {"kind": k}}
                       for k, v in _KINDS.items()]
    out["facts"].append("A table, a list, verse or a dialogue is none of these, and is set "
                        f"with: harness ruling patch {ref}")


def _turn(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    from .generate import text_neighbour
    page, prev = row["page"], text_neighbour(row["page"], book.root, -1)
    for ref, some in ((prev, slice(-3, None)), (page, slice(0, 3))):
        lines = book._body(ref)[some] if ref else []
        if lines:
            out["places"] += [_place(ref, (r["text"] or "").strip(), "", r["index"])
                              for r in lines]
            out["strips"].append(f"{lines[0]['line_id']}/{lines[-1]['line_id']}")
            out["line"] = lines[0]["line_id"]
    out |= {"asks": f"does anything run on from {prev} to {page}?", "ref": page, "lines": True}
    if asked:
        means = asked["means"]
        out["facts"].append((f"The first line's indent says: {means}" if means != "—" else
                             "The first line's indent could not be measured")
                            + f". The label of its zone: {asked['label']}")
    out["choices"] += [{"label": v, "table": table, "set": {"ruling": k}}
                       for k, v in _TURNS.items()]


def _runover(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    ref = ref_of_line(row["line"])
    out |= {"asks": "does this note run on from the page before?", "ref": ref,
            "line": row["line"], "strips": [f"{row['line']}/{row['line']}"],
            "places": [_place(ref, asked["text"] if asked else book.round(row["line"], 0))]}
    out["choices"] = out["choices"] or [
        {"label": "yes, it runs on", "table": table, "set": {}}]
    out["facts"].append("If it is a note of this page whose marker was lost, put the marker "
                        "back in the text: alt-o opens the line")


def _compound(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    form = row["form"]
    pieces = form.split("-")
    parts = dict.fromkeys(["-".join(pieces[:k]) for k in range(1, len(pieces))]
                          + ["-".join(pieces[k:]) for k in range(1, len(pieces))])
    places = _standing(book, form)
    out |= {"form": form, "asks": "which part of it is not native?", "places": places,
            "ref": places[0]["ref"] if places else (asked or {}).get("ref", ""),
            "at": places[0]["line"] if places else "",
            "forms": [form] if len(places) == MOST else []}
    out["choices"] += [*({"label": f"{p} is not", "table": table, "set": {"part": p}}
                         for p in parts),
                       {"label": "all of it is native", "table": table, "set": {"part": "none"}}]


def _hyphen(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    word = row["word"]
    whole = "".join(word.rsplit("-", 1))
    out |= {"form": word, "asks": "does the hyphen at the line's end belong to the word?",
            "forms": [whole, word]}
    if asked:
        ids = [r.get("line_id") for r in book.lines(asked["ref"])]
        # Where the word goes on is the line below, unless the page ends.
        ends = ids[min(ids.index(asked["line"]) + 1, len(ids) - 1)]
        out |= {"ref": asked["ref"], "line": asked["line"],
                "places": [_place(asked["ref"], asked["context"], word)],
                "strips": [f"{asked['line']}/{ends}"]}
    out["facts"] += [f"Elsewhere, {s}" for s in book.halves(word)]
    out["choices"] += [{"label": f"no: {whole}", "table": table, "set": {"ruling": "close"}},
                       {"label": f"yes: {word}", "table": table, "set": {"ruling": "keep"}}]


def _picture(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    a = asked or book.hung.about(row["picture"])
    out |= {"asks": "what does it show, for a reader who cannot see it?", "ref": a["ref"],
            "picture": row["picture"], "boxes": _boxes(table, row, ("alt", "longer"))}
    out["facts"] += [s for s in (a["caption"] and f"The caption: {a['caption']}",
                                 a["entry"] and f"On {a['entry']}: {a['gloss']}") if s]


def _other(book: Book, table: str, row: dict, asked: dict | None, out: dict) -> None:
    """A row of a table nothing is asked of here, which somebody doubts."""
    from .evidence import of
    line = row.get("line") or row.get("first") or ""
    out |= {"ref": ref_of_line(line) or row.get("page", ""), "line": line, "asks": table,
            "places": [_place("", s) for s in of(book, table, row)],
            "boxes": _boxes(table, out_row(row),
                            tuple(c for c in settable(table) if c != "note"))}


_ABOUT = {"language": _word, "dictionary": _word, "language_here": _here, "misprint": _here,
          "entity_link": _named, "as_printed": _spelling, "band": _band, "page_join": _turn,
          "note_runover": _runover, "compound": _compound, "hyphen": _hyphen,
          "picture_text": _picture}
