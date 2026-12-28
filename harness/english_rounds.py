"""A round of agents on a book's English: whole tales, handed out and taken back.

Two agents work on a tale, one after the other. The `translator` puts it into English; the
`english-editor` then edits that as an English text. The coordinator reads what the second
one changed beside the wording it was given (`to_read`). A batch is cut when the round is
queued, and kept (`review/_rounds/english/ROUND/`), so an agent may start at any time.

What an agent is given and what it gives back are both files under `scratch/translation/`,
prose under a heading for each block (`parse`).
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from . import chapters, english_words
from . import english as E
from . import translation as T
from .dispatch import take
from .layout import lang
from .names import keyed
from .ns import TEI_NS
from .refs import parse_ref

DIR = Path("review/_rounds/english")
FILES = Path("scratch/translation")
AGENTS = {"translator": "translate", "english-editor": "edit"}
#: Short tales share a batch up to this many letters of the source.
SHARED = 12_000
#: A tale longer than this is split, and only where the print numbers its parts; a text of
#: twice this with no parts, an introduction, between paragraphs.
LONG = 30_000
#: How many blocks on either side of one that is asked for are given with it, for the sense.
AROUND = 3

_PART = re.compile(r"\s*(?:[IVXLC]+|\d{1,2})\.\s*")


class NoRound(ValueError):
    """There is no such round, or it cannot be cut."""


# --- tales ------------------------------------------------------------------------------

@dataclass
class Tale:
    """One text of the book as its Contents has it, and its blocks in order, each
    `(ref, n, unit)`. `parts` is where the print numbers a new part."""
    id: str
    title: str
    title_en: str
    blocks: list[tuple[str, int, dict]] = field(default_factory=list)
    parts: list[int] = field(default_factory=list)


def pages(root: Path) -> list[str]:
    from .paths import all_refs
    return sorted(all_refs(root, "tei"), key=parse_ref)


def tales(root: Path, tick=None) -> list[Tale]:
    """Every text of the book with prose in it, in the book's order.

    A block is the text's whose milestone stands before it; a page's footnotes are the
    text's their numbers stand in, since the foot of a page can hold two texts' notes."""
    from .tei_html import page_source
    toc = {e["id"]: e for e in chapters._in_toc(root)}
    declared = {r: d for d in chapters.declared(root) for r in d["refs"]}
    out: dict[str, Tale] = {}
    now = ""
    refs = pages(root)
    for done, ref in enumerate(refs, 1):
        path, _ = page_source(ref, root)
        units = T.units(root, ref) if path else []
        now = declared[ref]["id"] if ref in declared else now
        left = dict(enumerate(units, 1))
        notes: dict[str, str] = {}
        for el in etree.parse(str(path)).getroot().iter(f"{{{TEI_NS}}}*") if path else ():
            name = etree.QName(el).localname
            if name == "milestone" and el.get("n") in toc:
                now = el.get("n")
            elif name == "ref" and el.get("type") == "note":
                notes.setdefault(el.get("n") or "", now)
            if name not in ("p", "note", "signed", "dateline", *T.PATCH_UNITS):
                continue
            if now in out and _PART.fullmatch("".join(el.itertext())):
                out[now].parts.append(len(out[now].blocks))
            src = T.key(el)
            n = next((n for n, u in left.items() if u["src"] == src), 0)
            if not n:
                continue
            at = notes.get(el.get("n") or "", now) if el.get("place") == "bottom" else now
            e = toc.get(at) or next((d for d in declared.values() if d["id"] == at), {})
            t = out.setdefault(at, Tale(at, *(" ".join(filter(None, (
                f"{e['number']}." if e.get("number") else "", e.get(k) or "")))
                for k in ("title", "title_en"))))
            t.blocks.append((ref, n, left.pop(n)))
        if tick is not None:
            tick(ref, done, len(refs))
    return list(out.values())


# --- what is left -----------------------------------------------------------------------

#: `{kind: what it lists}`, in the order the work is done.
KINDS = {
    "title": "a title of the Contents with no English",
    "missing": "a block with no English",
    "changed": "a block whose source was corrected since its English was made",
    "name": "a name of the source the English does not mark",
    "doubt": "what the translator was unsure of",
    "source": "what looks wrong with the source itself: a misprint, or a word misread",
    "unedited": "English nobody has edited",
    "unread": "edited English nobody has read over",
    "yours": "new English for a block the editor had worded, whose source was corrected",
}


def titles(root: Path) -> list[dict]:
    """The Contents' printed titles with no English."""
    if lang(root) == "en":
        return []
    return [{"at": f"title {e['id']}", "title": e["title"]} for e in chapters.load_toc(root)
            if e.get("id") and (e.get("title") or "").strip()
            and not (e.get("title_en") or "").strip()]


def of_page(root: Path, ref: str) -> dict[str, list[dict]]:
    """What is left to do on one page, by kind, each block by its handle."""
    want = T.units(root, ref)
    stored = T.load(root, ref).get("units") or []
    have = {u["src"]: u for u in stored}
    out: dict[str, list[dict]] = defaultdict(list)
    for n, u in enumerate(want, 1):
        at, got = E.handle(ref, n), have.get(u["src"])
        if got is None:
            was = E.before(stored, want, u["src"])
            out["changed" if was else "missing"].append(
                {"at": at, "kind": u["kind"], "letters": len(u["text"])})
            continue
        out["name"] += [{"at": at, "printed": keyed(p, root)} for p in E.unmarked(u, got["en"])]
        if note := got.get("note"):
            out[note["class"]].append({"at": at, "says": note["text"]})
        if got.get("was"):
            out["yours"].append({"at": at, "you_had": got["was"]})
        if not got["edited"]:
            out["unedited"].append({"at": at, "by": got["by"]})
        elif got["review"] == T.UNREAD:
            out["unread"].append({"at": at, "edited": got["edited"]})
    return out


def left(root: Path, refs: list[str], tick=None) -> dict[str, list[dict]]:
    """Everything left to do on these pages, by kind; the titles with the whole book."""
    out: dict[str, list[dict]] = {k: [] for k in KINDS}
    if set(refs) >= set(pages(root)):
        out["title"] = titles(root)
    for done, ref in enumerate(refs, 1):
        for k, rows in of_page(root, ref).items():
            out[k] += rows
        if tick is not None:
            tick(ref, done, len(refs))
    return out


# --- cutting a round --------------------------------------------------------------------

def folder(root: Path, id_: str) -> Path:
    if not re.fullmatch(r"[\w.-]+", id_):
        raise NoRound(f"round {id_!r}: letters, digits, `.`, `_` and `-`")
    return Path(root) / DIR / id_


def load(root: Path, id_: str) -> dict:
    p = folder(root, id_) / "queue.json"
    if not p.exists():
        raise NoRound(f"no round {id_} is queued here: `translation queue {id_} …`")
    return json.loads(p.read_text(encoding="utf-8"))


def here(root: Path) -> list[str]:
    return sorted(p.parent.name for p in (Path(root) / DIR).glob("*/queue.json"))


def state(root: Path, id_: str, batch: str) -> str:
    at = folder(root, id_)
    return ("back" if (at / "back" / batch).exists() else
            "out" if (at / "claims" / batch).exists() else "waiting")


def _asked(root: Path, t: Tale, agent: str, stored: dict[str, dict]) -> list[str] | None:
    """The blocks of a tale this agent has work on, by handle; None where it is not ready
    for the agent."""
    have = {(ref, n): stored[ref].get(u["src"]) for ref, n, u in t.blocks}
    if agent == "translator":
        return [E.handle(ref, n) for ref, n, u in t.blocks if have[ref, n] is None]
    if any(x is None for x in have.values()):
        return None
    return [E.handle(ref, n) for ref, n, u in t.blocks if (x := have[ref, n])
            and (not x["edited"] or E.unmarked(u, x["en"])
                 or (x.get("note") or {}).get("class") == "doubt")]


def _titled(root: Path) -> dict[str, dict[str, str]]:
    """`{tale: {`title ID`: the title}}`: the titles with no English, each given with the
    text it heads; a chapter's or a section's with the first text in it."""
    want = {r["at"]: r["title"] for r in titles(root)}
    ids = {e["id"] for e in chapters._in_toc(root)}
    out: dict[str, dict[str, str]] = {}
    ahead: dict[str, str] = {}
    for e in chapters.load_toc(root):
        if (at := f"title {e.get('id')}") in want:
            ahead[at] = want[at]
        if e.get("id") in ids and ahead:
            out[e["id"]], ahead = ahead, {}
    return out


def _near(t: Tale, todo: set[str]) -> Tale:
    """The tale down to the blocks asked for and those about them: one paragraph to do in a
    long text is not a reason to read all of it."""
    at = [i for i, (r, n, _) in enumerate(t.blocks) if E.handle(r, n) in todo]
    keep = sorted({j for i in at for j in range(max(0, i - AROUND), i + AROUND + 1)
                   if j < len(t.blocks)})
    return Tale(t.id, t.title, t.title_en, [t.blocks[i] for i in keep],
                sorted({sum(i < c for i in keep) for c in t.parts}))


def _split(t: Tale) -> list[list[tuple[str, int, dict]]]:
    """A long tale's blocks in as few pieces as the print's own numbered parts allow."""
    size = lambda bs: sum(len(u["text"]) for _, _, u in bs)
    if size(t.blocks) <= LONG:
        return [t.blocks]
    cuts = [0, *sorted({c for c in t.parts if 0 < c < len(t.blocks)}), len(t.blocks)]
    out: list[list] = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        part = t.blocks[a:b]
        if out and size(out[-1]) + size(part) <= LONG:
            out[-1] += part
        else:
            out.append(list(part))
    return [x for piece in out for x in (_paragraphs(piece) if size(piece) > 2 * LONG
                                         else [piece])]


def _paragraphs(blocks: list[tuple[str, int, dict]]) -> list[list[tuple[str, int, dict]]]:
    """An introduction, which numbers no parts and is more than an agent holds: cut where a
    paragraph begins, never where one runs on over a page."""
    out: list[list] = [[]]
    size = 0
    for b in blocks:
        first = next((c for c in b[2]["text"] if c.isalpha()), "")
        if size >= LONG * 3 // 4 and b[2]["kind"] == "p" and first.isupper():
            out.append([])
            size = 0
        out[-1].append(b)
        size += len(b[2]["text"])
    return out


def cut(root: Path, id_: str, refs: list[str], agent: str, by: str,
        only: set[str] | None = None, tick=None) -> dict:
    """The round's batches: every tale standing on `refs`, or `only` those named, that has
    work for this agent. Writes nothing. A tale another round has out is left to it."""
    asked = set(refs)
    untitled = _titled(root) if agent == "translator" else {}
    stored = {ref: {u["src"]: u for u in T.load(root, ref).get("units") or []}
              for ref in pages(root)}
    out_now = {h for r in here(root) if r != id_ for b in load(root, r)["batches"]
               if state(root, r, b["id"]) != "back" for h in b["asks"]}
    batches: list[dict] = []
    waiting: list[str] = []
    elsewhere = 0
    for t in tales(root, tick):
        if (only is not None and t.id not in only) or not asked & {r for r, _, _ in t.blocks}:
            continue
        todo = _asked(root, t, agent, stored)
        title = untitled.get(t.id, {})
        if todo is None:
            waiting.append(t.id)
            continue
        if out_now & set(todo):
            elsewhere += 1
            continue
        for i, piece in enumerate(_split(_near(t, set(todo)) if todo else t)):
            mine = [E.handle(r, n) for r, n, _ in piece]
            asks = [h for h in mine if h in set(todo)]
            if i == 0:
                asks += title
            if not asks:
                continue
            size = sum(len(u["text"]) for _, _, u in piece)
            row = {"tale": t.id, "title": t.title, "title_en": t.title_en, "blocks": mine,
                   "titles": title if i == 0 else {}}
            if batches and batches[-1]["letters"] + size <= SHARED:
                b = batches[-1]
                b["tales"].append(row)
                b["asks"] += asks
                b["letters"] += size
            else:
                batches.append({"id": f"{agent}-{len(batches) + 1:02}", "agent": agent,
                                "tales": [row], "asks": asks, "letters": size})
    # A block is found again by its source, if the pages are built anew meanwhile.
    for b in batches:
        b["src"] = {}
        for ref in dict.fromkeys(h.rpartition(".")[0] for x in b["tales"] for h in x["blocks"]):
            for n, u in enumerate(T.units(root, ref), 1):
                if (h := E.handle(ref, n)) in {h for x in b["tales"] for h in x["blocks"]}:
                    b["src"][h] = u["src"]
    return {"round": id_, "agent": agent, "by": by, "batches": batches,
            "untranslated": waiting, "elsewhere": elsewhere}


def queue(root: Path, round_: dict) -> None:
    at = folder(root, round_["round"])
    if (at / "queue.json").exists():
        raise NoRound(f"round {round_['round']} is queued already: name another. Any number "
                      "may run at once")
    for d in ("claims", "back", "was"):
        (at / d).mkdir(parents=True, exist_ok=True)
    (at / "queue.json").write_text(json.dumps(round_, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")


def release(root: Path, id_: str) -> list[str]:
    """Offer again the batches that were taken and never came back."""
    gone = [b["id"] for b in load(root, id_)["batches"] if state(root, id_, b["id"]) == "out"]
    for b in gone:
        (folder(root, id_) / "claims" / b).unlink(missing_ok=True)
    return gone


# --- handing a batch over ---------------------------------------------------------------

def given(id_: str, batch: str) -> Path:
    """The file an agent reads."""
    return FILES / f"{id_}-{batch}.given.md"


def source_of(id_: str, batch: str) -> Path:
    """The source of a batch whose agent works from the English."""
    return FILES / f"{id_}-{batch}.source.md"


def answer(id_: str, batch: str) -> Path:
    """The file an agent writes."""
    return FILES / f"{id_}-{batch}.md"


def claim(root: Path, id_: str, at: Path = Path()) -> dict | None:
    """Take the round's next batch and write out what its agent reads, under `at`; None
    where every batch is taken."""
    round_ = load(root, id_)
    for b in round_["batches"]:
        if take(folder(root, id_) / "claims" / b["id"]):
            return {"batch": b["id"], "by": round_["by"], **write_given(root, id_, b, at)}
    return None


def write_given(root: Path, id_: str, b: dict, at: Path = Path()) -> dict:
    from .atomic import write_atomic
    files = {"read": given(id_, b["id"]), "write": answer(id_, b["id"])}
    main, source = _rendered(root, b)
    write_atomic(at / files["read"], main)
    if source:
        files["source"] = source_of(id_, b["id"])
        write_atomic(at / files["source"], source)
    return {**{k: str((at / v).resolve()) for k, v in files.items()},
            "tales": len(b["tales"]), "blocks": len(b["asks"])}


def _rendered(root: Path, b: dict) -> tuple[str, str]:
    editing, asks = b["agent"] == "english-editor", set(b["asks"])
    known = english_words.rows(root)
    out, source, plains = [], [], T.plains(root)
    for t in b["tales"]:
        by_page: dict[str, tuple[list[dict], list[dict]]] = {}
        units = {}
        for h in t["blocks"]:
            ref, _, n = h.rpartition(".")
            if ref not in by_page:
                by_page[ref] = T.units(root, ref), T.load(root, ref).get("units") or []
            u = next((u for u in by_page[ref][0] if u["src"] == b["src"][h]), None)
            if u:
                units[h] = u
        out.append(f"# {t['tale']}: {t['title_en'] or t['title'] or 'no title'}\n")
        if words := english_words.of_text(root, [u["text"] for u in units.values()], known):
            out.append("Words the dictionary has:\n" + "".join(
                f"- «{w['word']}»: {w['as']}\n" for w in words))
        out += [f"## {h}\n{keyed(title, root)}\n" for h, title in t["titles"].items()]
        for h, u in units.items():
            ref = h.rpartition(".")[0]
            want, stored = by_page[ref]
            got = next((x for x in stored if x["src"] == u["src"]), None)
            russian = keyed(u["text"], root)
            facts = []
            if h not in asks:
                facts.append("(for the sense: not yours)")
            names = E.unmarked(u, got["en"]) if got else u["mentions"]
            if names and h in asks:
                facts.append("@names " + " | ".join(keyed(p, root) for p in names))
            # An editor sees a form by its key; one with no mark of the notation has none to show.
            native = [f for f in u["native"] if not T.in_plain_letters(f, root) and (
                      not editing
                      or keyed(f, root) == f and f in T.tokens((got or {}).get("en", "")))]
            if native and h in asks:
                facts.append("@native " + " ".join(keyed(f, root) for f in native))
            plain = {f: p for f in u["native"] if (p := plains.get(f))
                     and (not editing or f in (got or {}).get("en", ""))}
            if plain and h in asks:
                facts.append("@plain " + " ".join(f"{keyed(f, root)}={keyed(p, root)}"
                                                  for f, p in plain.items()))
            note = (got or {}).get("note") or {}
            if editing and note.get("class") == "doubt":
                facts.append("@doubt " + keyed(note["text"], root))
            if not got and (was := E.before(stored, want, u["src"])):
                facts.append("@before " + keyed(was["en"], root).replace("\n\n", " ¶ "))
            body = keyed(got["en"], root) if got and (editing or h not in asks) else russian
            out.append(f"## {h} {u['kind']}\n" + "".join(f + "\n" for f in facts) + f"\n{body}\n")
            if editing:
                source.append(f"## {h}\n{russian}\n")
    return "\n".join(out), "\n".join(source)


# --- taking it back ---------------------------------------------------------------------

@dataclass
class Said:
    """What a file says of one block."""
    en: str | None = None
    marks: list[tuple[str, str]] = field(default_factory=list)
    note: dict | None = None
    keep_note: bool = True
    word: str = ""


#: The lines of an answer that are no English: `same`, `right` and `was` alone, the others
#: with what follows them.
_ALONE = ("same", "right", "was", "settled")
_WITH = ("mark", "doubt", "source")


def parse(text: str) -> tuple[dict[str, Said], list[str]]:
    """`{handle: what is said of it}` and what is wrong with the file.

    `## 1-394.2`, or several handles that take one word, then the block's English, then any
    of `@same` (read, and left as it is), `@mark printed = the [English] words`,
    `@doubt why`, `@source what looks wrong with it`, `@settled` (the doubt is answered);
    from a coordinator `@right`, `@was` (put the old wording back). `## the rest` is every
    block of the batch the file does not name."""
    out: dict[str, Said] = {}
    errors: list[str] = []
    parts = re.split(r"^##[ \t]+(.+?)[ \t]*$", text, flags=re.M)
    if parts[0].strip():
        errors.append("the file opens with something before its first `## PP-NNN.N`")
    for heading, body in zip(parts[1::2], parts[2::2], strict=True):
        said, lines = Said(), []
        for line in body.split("\n"):
            m = re.match(r"@(\w+)\s*(.*)", line)
            if not m:
                lines.append(line)
                continue
            what, rest = m.group(1), m.group(2).strip()
            if what in _ALONE and not rest:
                if what == "settled":
                    said.keep_note = False
                else:
                    said.word = what
            elif what == "mark" and " = " in rest:
                a, b = rest.split(" = ", 1)
                said.marks.append((a.strip().strip("«»"), b.strip()))
            elif what in ("doubt", "source") and rest:
                said.note, said.keep_note = {"class": what, "text": rest}, False
            else:
                errors.append(f"{heading}: `{line.strip()[:60]}` — one of "
                              + ", ".join(f"@{w}" for w in (*_ALONE, *_WITH))
                              + ", a mark as `@mark printed = English words`")
        said.en = "\n".join(lines).strip() or None
        if said.en and said.word:
            errors.append(f"{heading}: English and @{said.word} both: which?")
        names = ([heading] if heading == "the rest" or heading.startswith("title ") else
                 [h for h in heading.split() if h not in ("p", "quote", "footnote", "commentary",
                                                          *T.PATCH_UNITS)])
        if len(names) > 1 and (said.en or said.marks or not said.keep_note):
            errors.append(f"{heading}: several blocks take one word between them, no English")
        for n in names:
            if n in out:
                errors.append(f"{n}: named twice")
            out[n] = said
    return out, errors


def flowed(en: str, kind: str) -> str:
    """The English with the line ends of whoever typed it taken out of its prose. Verse and
    a table's lines keep theirs."""
    if kind not in ("p", "footnote", "commentary"):
        return "\n".join(line.strip() for line in en.split("\n"))
    paras = re.split(r"\n\s*\n", en)
    return T.PARA.join(" ".join(p.split()) for p in paras if p.strip())


def batch_of(root: Path, id_: str, batch: str) -> dict:
    for b in load(root, id_)["batches"]:
        if b["id"] == batch:
            return b
    raise NoRound(f"round {id_} has no batch {batch}")


def put(root: Path, id_: str, batch: str, text: str, commit: bool = False) -> dict:
    """Take an agent's file in, block by block: what of it stands, what is refused and why,
    and the blocks it was given and says nothing of."""
    round_, b = load(root, id_), batch_of(root, id_, batch)
    return _take(root, b, text, round_["by"], AGENTS[b["agent"]], commit,
                 keep=folder(root, id_) / "was" / b["id"],
                 done=folder(root, id_) / "back" / b["id"])


def _take(root: Path, b: dict, text: str, by: str, role: str, commit: bool,
          keep: Path | None = None, done: Path | None = None,
          was: dict[str, dict] | None = None) -> dict:
    said, wrong = parse(text)
    asks, reading = list(b["asks"]), role == "read"
    rest = said.pop("the rest", None)
    if rest and rest.word:
        said |= {h: rest for h in asks if h not in said}
    refused = [{"at": "", "why": w} for w in wrong]
    refused += [{"at": h, "why": "not one of the blocks you were given"}
                for h in said if h not in asks]
    filed: list[str] = []
    if wrong:
        return {"filed": filed, "refused": refused, "silent": [], "committed": False}
    by_ref: dict[str, dict[str, E.Change]] = defaultdict(dict)
    old: dict[str, dict] = {}
    for h, s in said.items():
        if h not in asks:
            continue
        if h.startswith("title "):
            if why := _title(root, h.removeprefix("title "), s.en or "", commit):
                refused.append({"at": h, "why": why})
            else:
                filed.append(h)
            continue
        ref, src = h.rpartition(".")[0], b["src"][h]
        unit = next((u for u in T.units(root, ref) if u["src"] == src), None)
        stored = next((u for u in T.load(root, ref).get("units") or [] if u["src"] == src), None)
        allowed = ("right", "was") if reading else ("same",)
        if unit is None:
            refused.append({"at": h, "why": "its source was corrected since the batch was cut"})
        elif s.word and s.word not in allowed:
            refused.append({"at": h, "why": f"@{s.word} is not yours to say"})
        elif role == "translate" and s.en is None:
            refused.append({"at": h, "why": "no English under it"})
        elif s.word == "was" and h not in (was or {}):
            refused.append({"at": h, "why": "there is no old wording to put back"})
        elif not (s.en or s.word or s.marks or not s.keep_note):
            refused.append({"at": h, "why": "nothing is said of it: its English, or @"
                                            + allowed[0]})
        else:
            en = (was or {})[h]["en"] if s.word == "was" else s.en
            by_ref[ref][h] = E.Change(src, flowed(en, unit["kind"]) if s.en else en,
                                      tuple(s.marks), s.note, s.keep_note)
            if stored:
                old[h] = stored
    for ref, changes in by_ref.items():
        got = E.put(root, ref, list(changes.values()), by, role, commit)
        names = {c.src: h for h, c in changes.items()}
        filed += [names[s] for s in got["filed"]]
        refused += [{"at": names[s], "why": w} for s, whys in got["errors"].items()
                    for w in whys]
    if commit and filed:
        if keep is not None:
            before = json.loads(keep.read_text()) if keep.exists() else {}
            # The first wording kept is the one the round began from.
            keep.write_text(json.dumps({**{h: old[h] for h in filed if h in old}, **before},
                                       ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if done is not None:
            had = done.read_text().split("\n") if done.exists() else []
            done.write_text("\n".join(dict.fromkeys(filter(None, [*had, *filed]))) + "\n")
    before_now = set(done.read_text().split("\n")) if done is not None and done.exists() else set()
    silent = [h for h in asks if h not in said and h not in before_now]
    return {"filed": filed, "refused": refused, "silent": silent,
            "committed": bool(commit and filed)}


def _title(root: Path, id_: str, en: str, commit: bool) -> str:
    """Put a title's English in the Contents, or say why not."""
    p = Path(root) / "edition" / "toc.json"
    with E.alone(root):
        return _titled_in(p, root, id_, en, commit)


def _titled_in(p: Path, root: Path, id_: str, en: str, commit: bool) -> str:
    from .atomic import write_atomic
    from .names import expand
    doc = json.loads(p.read_text(encoding="utf-8"))
    e = next((e for e in doc["entries"] if e.get("id") == id_), None)
    if e is None:
        return "the Contents has no such entry"
    got = expand(" ".join(en.split()), root, allowed=e.get("title") or "")
    if there := (e.get("title_en") or "").strip():
        return "" if there == got.text else "it has English already"
    if got.refused or not got.text:
        return "; ".join(got.refused) or "no English under it"
    if commit:
        e["title_en"] = got.text
        write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return ""


def reconcile(root: Path, id_: str) -> list[dict]:
    """Each batch of a round: waiting, out with an agent or back, and what it was given that
    has no answer yet."""
    out = []
    for b in load(root, id_)["batches"]:
        st, back = state(root, id_, b["id"]), folder(root, id_) / "back" / b["id"]
        when = folder(root, id_) / "claims" / b["id"]
        filed = set(back.read_text().split("\n")) if back.exists() else set()
        rest = [h for h in b["asks"] if h not in filed]
        out.append({"batch": b["id"], "tales": " ".join(t["tale"] for t in b["tales"]),
                    "state": st,
                    "claimed_at": when.read_text().strip()[:16] if when.exists() else "",
                    "asked": len(b["asks"]), "open": len(rest),
                    "left": " ".join(rest) if st == "back" else "",
                    "unread": len(_unread(root, id_, b, ""))})
    return out


# --- reading it over --------------------------------------------------------------------

def _was(root: Path, id_: str, batch: str) -> dict[str, dict]:
    p = folder(root, id_) / "was" / batch
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _unread(root: Path, id_: str, b: dict, by: str) -> dict[str, dict]:
    """`{handle: block}` an English editor's batch edited and nobody has read over; not
    those `by` edited."""
    if b["agent"] != "english-editor":
        return {}
    out = {}
    for h in _was(root, id_, b["id"]):
        u = next((u for u in T.load(root, h.rpartition(".")[0]).get("units") or []
                  if u["src"] == b["src"][h]), None)
        if u and u["edited"] not in ("", by) and u["review"] == T.UNREAD:
            out[h] = u
    return out


def to_read(root: Path, id_: str, by: str, at: Path = Path()) -> dict | None:
    """The next batch for the coordinator `by`: each tale through, a block the editor
    changed with its old wording above the new. None where nothing is left to them."""
    from .atomic import write_atomic
    for b in load(root, id_)["batches"]:
        if state(root, id_, b["id"]) != "back" or not (new := _unread(root, id_, b, by)):
            continue
        was, out = _was(root, id_, b["id"]), []
        changed = 0
        for t in b["tales"]:
            out.append(f"# {t['tale']}: {t['title_en'] or t['title'] or 'no title'}\n")
            for h in t["blocks"]:
                if h not in new:
                    continue
                a, z = keyed(was[h]["en"], root), keyed(new[h]["en"], root)
                changed += a != z
                out.append(f"## {h}\n" + (f"@was\n{a}\n\n@now\n{z}\n" if a != z
                                          else f"@same\n{z}\n"))
                n, o = new[h].get("note"), was[h].get("note")
                if n != o:
                    out.append(f"@note was {json.dumps(o, ensure_ascii=False)}, now "
                               f"{json.dumps(n, ensure_ascii=False)}\n")
        p = FILES / f"{id_}-{b['id']}.read.md"
        write_atomic(at / p, "\n".join(out))
        return {"batch": b["id"], "read": str(p), "blocks": len(new), "changed": changed}
    return None


def read_over(root: Path, id_: str, batch: str, text: str, by: str,
              commit: bool = False) -> dict:
    """What the coordinator says of a batch's blocks: `@right`, `@was`, or its words set
    right. A block nobody names stays unread."""
    b = batch_of(root, id_, batch)
    new = _unread(root, id_, b, by)
    return _take(root, {**b, "asks": list(new)}, text, by, "read", commit,
                 was=_was(root, id_, batch))
