"""What a book's text leaves open for a ruling: every open question, by kind.

A kind is one judgement, and names the table its answer goes in. Each question is the
generator's or a detector's own, asked again on every run, so one that has been answered is
gone from the list and nothing keeps a second record of what is open. `ruling open` counts
them, `ruling queue` deals them out to agents and `ruling edit` puts them to the editor.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from .parallel import cpu_workers, pchunks


class Kind(NamedTuple):
    table: str                      # where its answer goes
    agent: str                      # which agent is sent it; blank, none
    asks: str


KINDS = {
    "band": Kind("band", "layout", "what a block of text the zones do not name is"),
    "page_join": Kind("page_join", "layout", "whether something runs on across a page turn"),
    "note_runover": Kind("note_runover", "layout",
                         "whether a note with no marker runs over from the page before"),
    "compound": Kind("compound", "layout", "which part of a native compound is English"),
    "word": Kind("language", "word", "what language a native word is in, and what it means"),
    "hyphen": Kind("hyphen", "word", "whether the hyphen a line end left belongs to its word"),
    "spelling": Kind("as_printed", "", "whether a word no dictionary has is what the book "
                                       "prints"),
    "which_entry": Kind("entity_link", "entry", "which entry a name means on its line, where "
                                                "no rule can say"),
    "no_entry": Kind("entity_link", "entry", "what entry a name should have, or that it needs "
                                             "none"),
    "picture_text": Kind("picture_text", "picture", "what a picture shows, for a reader who "
                                                    "cannot see it"),
}
#: Which kinds one reading of the pages answers.
_TOGETHER = {"built": ("band", "page_join", "note_runover", "which_entry"),
             "compound": ("compound",), "word": ("word",), "hyphen": ("hyphen",),
             "spelling": ("spelling",), "no_entry": ("no_entry",),
             "picture_text": ("picture_text",)}
#: Fewer pages than this are asked in this process: starting another costs more.
_APART = 40


def ask(root: Path, refs: list[str], kinds: tuple[str, ...] = tuple(KINDS),
        tick: Callable | None = None) -> dict[str, list[dict]]:
    """`{kind: its open questions on these pages}`, in the pages' order. Each has `row`, the
    name its answer goes by, and `ref`, the page it is first asked on."""
    jobs = _jobs(root, refs, kinds)
    out: dict[str, list[dict]] = {k: [] for k in kinds}
    few = len(refs) <= _APART
    named = tick and (lambda job, done, total: tick(job[1], done, total))
    for got in pchunks(_asked, jobs, jobs=1 if few else None, tick=named):
        for k, rows in got.items():
            out[k] += rows
    return out


def arriving(root: Path, refs: list[str], kinds: tuple[str, ...]) -> Iterator[tuple[str, list]]:
    """`ask` for a screen that is up already: each kind's questions as they come in, a
    stretch of pages at a time and in the pages' order, then `(kind, None)` once it has no
    more."""
    jobs = _jobs(root, refs, kinds, 16)
    got: dict[int, dict] = {}
    due = {k: [i for i, j in enumerate(jobs) if k in j[2]] for k in kinds}

    def ready():
        for k in [*due]:
            while due[k] and due[k][0] in got:
                yield k, got[due[k].pop(0)][k]
            if not due[k]:
                del due[k]
                yield k, None
    if len(refs) <= _APART:
        for i, j in enumerate(jobs):
            got[i] = _asked(j)
            yield from ready()
        return
    with ProcessPoolExecutor(cpu_workers(None, len(jobs))) as pool:
        futures = {pool.submit(_asked, j): i for i, j in enumerate(jobs)}
        for f in as_completed(futures):
            got[futures[f]] = f.result()
            yield from ready()


def _jobs(root: Path, refs: list[str], kinds: tuple[str, ...], parts: int = 4) -> list[tuple]:
    jobs = []
    for what, of in _TOGETHER.items():
        if not (mine := tuple(k for k in of if k in kinds)):
            continue
        # Building the pages is most of the work, and one page's answer needs no other's.
        n = parts if what == "built" and len(refs) > _APART and set(mine) - {"page_join"} else 1
        size = -(-len(refs) // n) or 1
        jobs += [(str(root), what, mine, refs[i:i + size])
                 for i in range(0, max(len(refs), 1), size)]
    return jobs


def _asked(job: tuple) -> dict[str, list[dict]]:
    from .look import look
    from .text import held
    root, what, kinds, refs = job
    root = Path(root)
    with held(), look():
        if what == "built":
            return _built(root, refs, kinds)
        return {what: {"compound": _compounds, "word": _words, "hyphen": _hyphens,
                       "spelling": _spellings, "no_entry": _no_entry,
                       "picture_text": _pictures}[what](root, refs)}


def _built(root: Path, refs: list[str], kinds: tuple[str, ...]) -> dict[str, list[dict]]:
    """What the generator leaves open when it builds the pages."""
    from .readings import text_refs, zone_refs
    from .rulings import pending
    from .rulings_db import row_name
    # A plate has captions and no page to build.
    have = {*text_refs(root)} & {*zone_refs(root)}
    refs = [r for r in refs if r in have]
    out: dict[str, list[dict]] = {}
    if {"band", "note_runover", "which_entry"} & set(kinds):
        bands, notes, names = pending(root, refs)
        out["band"] = [{"row": f"{b['first']}/{b['last']}", **b} for b in bands]
        out["note_runover"] = [{"row": n["line"], **n} for n in notes]
        # One row answers a form however often its line prints it.
        out["which_entry"] = list({(r := row_name(root, "entity_link", n)): {"row": r, **n}
                                   for n in names}.values())
    if "page_join" in kinds:
        out["page_join"] = turns(root, refs)
    return {k: v for k, v in out.items() if k in kinds}


def turns(root: Path, refs: list[str]) -> list[dict]:
    """The page turns that neither the measured indent of the first line and the zone label
    between them, nor a ruling, settles: each by the page after it."""
    from .generate import _zone_opens, seam_verdict, text_neighbour
    from .seam import OPENS_MEANS
    from .text import book
    from .zones import load_splits
    text, splits = book(root), load_splits(root)
    rows = []
    for ref in refs:
        prev = text_neighbour(ref, root, -1, splits)
        if prev is None or seam_verdict(ref, root, text)[0]:
            continue
        ink = (text.opens.get(ref) or {}).get("opens", "")
        rows.append({"row": ref, "ref": ref, "prev": prev, "opens": ink or "unmeasured",
                     "means": OPENS_MEANS.get(ink, "—"),
                     "label": _zone_opens(ref, root, text) or "none"})
    return rows


def _compounds(root: Path, refs: list[str]) -> list[dict]:
    from .names import key_of
    from .rulings import compound_candidates
    return [{"row": key_of(r["form"], root) or r["form"], "ref": r["refs"][0], **r}
            for r in compound_candidates(root, refs)]


def _words(root: Path, refs: list[str]) -> list[dict]:
    from .names import key_of
    from .refs import ref_of_line
    from .rulings import words_pending
    return [{"row": key_of(r["form"], root) or r["form"],
             "ref": ref_of_line(r["occurrences"][0]["line"]), **r}
            for r in words_pending(root, refs)]


def _hyphens(root: Path, refs: list[str]) -> list[dict]:
    from .hyphens import unsettled
    from .names import keyed
    from .text import book
    have = set(book(root).refs)
    # One ruling answers a word wherever it breaks.
    out: dict[str, dict] = {}
    for r in unsettled(root, [r for r in refs if r in have]):
        name = keyed(r["word"], root)
        row = out.setdefault(name.lower(), {"row": name.replace("{", "").replace("}", ""), **r,
                                            "write_as": name, "refs": []})
        if r["ref"] not in row["refs"]:
            row["refs"].append(r["ref"])
    return list(out.values())


def _spellings(root: Path, refs: list[str]) -> list[dict]:
    from .detectors import suggest_lexicon
    from .rulings_db import row_name
    return [{"row": row_name(root, "as_printed", {"line": "", "form": r["token"]}), "ref": r["first_seen"], **r}
            for r in suggest_lexicon(root, refs=refs)["tokens"]]


def _no_entry(root: Path, refs: list[str]) -> list[dict]:
    from .rulings_db import row_name
    from .unlisted import unlisted
    return [{"row": row_name(root, "entity_link", {"line": "", "form": r["form"]}), **r}
            for r in unlisted(root, refs)]


def _pictures(root: Path, refs: list[str]) -> list[dict]:
    """What the entries show stands on no page, so it is asked with the whole book."""
    from .picture_text import undescribed
    return [{**q, "look": str(q["look"] or "")}
            for q in undescribed(root, refs, {*pages(root)} <= {*refs})]


def pages(root: Path) -> list[str]:
    """Every page a question can stand on: those with a text, and the plates, whose captions
    hold native words too."""
    from .paths import all_refs
    from .readings import text_refs
    return sorted({*text_refs(root), *all_refs(root, "gt/fig")})


def short(kind: str, r: dict, root: Path) -> dict:
    """A question on one line of a list."""
    from .names import key_of, keyed
    if kind != "word":
        return {k: v for k, v in r.items() if k not in ("refs", "milestone")}
    return {"row": r["row"], "form": r["form"], "ref": r["ref"], "count": r["count"],
            "wants": "language" if not r["lang"] else
                     "meaning" if not (r["tags"] or r["same_as"] or r["gloss"] or r["description"]) else
                     "a second look",
            "lang": r["lang"], "tags": r["tags"], "same_as": named_there(r["same_as"], root),
            "gloss": keyed(r["gloss"], root), "spellings": " ".join(key_of(f, root) or f for f in r["spellings"][1:])}



def named_there(same_as: str, root: Path) -> str:
    """`chukchi:kɪˊtkaw` as a batch names it, `chukchi:kI'tkaw`."""
    from .names import key_of
    from .rulings_db import root_of
    stem, _, form = same_as.partition(":")
    return f"{stem}:{key_of(form, root_of(root, stem)) or form}" if same_as else ""


@lru_cache(maxsize=2)
def _printed_there(root: Path, _text: str) -> dict:
    """The other book's words, as the match reads them, once for each state of its text."""
    from .counterpart import other_index, table
    return other_index(root, table(root))


def elsewhere(root: Path, form: str) -> list[dict]:
    """The words another book prints that may be this one, by the correspondence table
    (`counterpart.match`): `{same_as, form, how, means, line}`, each its lemma there. A
    question, never a link: `part` shares one piece of a compound, `near` may be chance."""
    from . import counterpart
    from .layout import stem
    from .rulings import dictionary, gloss_line, headword, meaning
    from .text import glance
    if (t := counterpart.table(root)) is None or " " in form:
        return []
    other = t.other_root(root)
    said, name = dictionary(other), stem(other)
    m, out = counterpart.match(form, root, t, _printed_there(root, glance(other))), {}
    for x in m["matches"]:
        head = x["form"] if x["form"] in said and said[x["form"]].tags else headword(said, x["form"])
        if head in said:
            row = meaning(said, head)
            out.setdefault(head, {"same_as": f"{name}:{head}", "form": head,
                                  "how": "part" if x["part"] and (
                                      m["status"] == "exact" or x["form"].count("-") != form.count("-"))
                                  else m["status"],
                                  "means": gloss_line(said, row) if row else "", "line": x["line"]})
    return list(out.values())


def _pages_of(said: dict) -> str:
    return " ".join(dict.fromkeys(p for p, _ in said["at"]))


def full(kind: str, rows: list[dict], root: Path) -> list[dict]:
    """The questions as an agent is handed them: every form named by its key, and each word
    with every line it stands on, what the whole book sets beside it in quotation marks
    (`called`) or beside a phrase it is in (`phrases`), the dictionary words spelt much
    like it, and those of another book that may be the same (`elsewhere`)."""
    if kind in ("no_entry", "which_entry"):
        from .entity_batch import handed
        return handed(root, kind, rows)
    if kind == "picture_text":
        from .names import keyed
        return [{**r, **{c: keyed(r[c], root) for c in ("caption", "entry", "gloss")}}
                for r in rows]
    if kind != "word":
        return [short(kind, r, root) for r in rows]
    from .evidence import Book
    from .glossed import under
    from .names import key_of, keyed
    from .rulings import alike
    book = Book(root)
    near = alike(root, [r["form"] for r in rows])
    def key(f: str) -> str:
        return key_of(f, root) or ""
    return [{
        "key": key(r["form"]), "form": r["form"], "lang": r["lang"],
        "note": keyed(r["note"], root), "tags": r["tags"], "same_as": named_there(r["same_as"], root),
        "gloss": keyed(r["gloss"], root), "description": keyed(r["description"], root),
        "spellings": [f"{f} {{{key(f)}}}" for f in r["spellings"]],
        "occurrences": [
            {**o, "text": keyed(o["text"], root), "spelling": key(o["spelling"]),
             "said": "; ".join(f"{f}: {keyed(v, root)}" for f, v in o["said"].items()),
             **({"under": keyed(low, root)} if (low := under(
                 root, o["line"], o["spelling"])) else {})}
            for o in r["occurrences"]],
        "called": [{"gloss": keyed(x["text"], root), "pages": _pages_of(x)}
                   for x in book.called(*r["spellings"])],
        "phrases": [{"key": " ".join(map(key, x["form"].split())),
                     "gloss": keyed(x["text"], root), "pages": _pages_of(x)}
                    for x in book.phrases(*r["spellings"])],
        "alike": [{"key": key(n["form"]), **n} for n in near.get(r["form"], [])],
        "elsewhere": [{"same_as": named_there(n["same_as"], root), **{
            c: n[c] for c in ("form", "how", "means", "line")}}
            for n in elsewhere(root, r["form"])],
    } for r in rows]
