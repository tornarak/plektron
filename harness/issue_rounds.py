"""A round of agents over the finished edition, everything they find filed as an issue.

**What a list over the whole book can show is no page reader's to spot**: alone on its page a
link to the wrong place reads well, and beside the entry's other links it does not. So a round
is one of seven things (`WHAT`): the spellings no dictionary has, the native words a Chukchi
dictionary has with another letter (`dictionaries.py`), every link by its entry, the names the
links miss, what the lexicon says of each word, the pictures on sheets, or a run of pages read
through, which goes last.

A round is kept and claimed as a round of rulings is (`rounds.py`), under a folder of its own,
and a batch is a file to read (`FILES`). What came of it is in the issues, each naming its
batch in `round`, `r1/pages-02`; and, of the words that are printed so, in
`rulings/as_printed`.
"""
from __future__ import annotations

import random
import re
import shutil
import textwrap
from collections import Counter
from pathlib import Path

from . import issues as I
from . import questions as Q
from . import rounds as R
from . import rulings_db as db
from . import twice as T
from .dispatch import take
from .names import expand, keyed
from .parallel import ptrack
from .refs import norm_ref, parse_ref

DIR = Path("review/_rounds/issues")
#: What an agent reads and writes, from the repo's root.
FILES = Path("scratch/issues")
#: `{what a round goes through: the agent it is for}`.
WHAT = {"spelling": "list-reader", "dictionaries": "list-reader", "links": "list-reader", "names": "list-reader",
        "lexicon": "list-reader", "pictures": "list-reader", "pages": "proofreader"}
#: Words in a batch; pages, after which the next section opens a new one, and at most; and
#: pictures on a sheet and in a batch.
WORDS, PAGES, MOST, SHEET, PICTURES = 330, 10, 16, 12, 180
#: Words in a batch that each want a look at the scan.
LOOKS = 60
#: What asks of each word whether it is good, and has a file of those that are.
ASKED_EACH = ("spelling", "dictionaries")
#: Letters of links, names or the lexicon in a batch: a file an agent reads in a few goes.
CHARS = 90_000
#: How many of its places a word is given with; and a name the links miss.
PLACES, MISSED = 3, 8

NoRound = R.NoRound


def folder(root: Path, id_: str) -> Path:
    return R.folder(root, id_, DIR)


def load(root: Path, id_: str) -> dict:
    return R.load(root, id_, DIR)


def here(root: Path) -> list[str]:
    return R.here(root, DIR)


def batch_of(root: Path, name: str) -> tuple[str, dict]:
    """`r1/pages-02`: the round's name, and the batch."""
    id_, _, batch = name.partition("/")
    for b in load(root, id_)["batches"]:
        if b["id"] == batch:
            return id_, b
    raise NoRound(f"round {id_} has no batch {batch!r}: name it ROUND/BATCH, r1/pages-02")


# --- what there is to go through ---------------------------------------------------------

def pages(root: Path) -> list[str]:
    """Every page built, in the book's order."""
    from .tei_html import readable
    return sorted(readable(root), key=parse_ref)


def openings(root: Path) -> set[str]:
    """The pages a section of the Contents opens on."""
    from .chapters import milestones
    return {m["ref"] for ms in milestones(root).values() for m in ms}


def _runs(root: Path, refs: list[str], tick=None) -> list[list[str]]:
    """Pages in runs of about `PAGES`, cut where a section opens or the pages do not follow."""
    from .generate import text_neighbour
    from .zones import load_splits
    opens, splits = openings(root), load_splits(root)
    out: list[list[str]] = []
    for ref in ptrack(sorted(refs, key=parse_ref), tick):
        if not out or text_neighbour(ref, root, -1, splits) != out[-1][-1] \
                or len(out[-1]) >= MOST or (len(out[-1]) >= PAGES and ref in opens):
            out.append([])
        out[-1].append(ref)
    return out


def _gathered(runs: list[list[str]]) -> list[list[str]]:
    """Runs too short to send a reader out for, put together up to `PAGES`."""
    out: list[list[str]] = []
    for run in runs:
        if out and len(out[-1]) + len(run) <= PAGES:
            out[-1] += run
        else:
            out.append([*run])
    return out


def drawn(refs: list[str], one_in: int, seed: str) -> list[str]:
    """One page at random of every `one_in` in the book's order, so that the share is spread
    over all of it. The same pages and `seed` draw the same."""
    refs, pick = sorted(refs, key=parse_ref), random.Random(seed)
    return [pick.choice(refs[i:i + one_in]) for i in range(0, len(refs), one_in)]


def two_ways(root: Path) -> list[dict]:
    """The words the text has in two spellings nobody has ruled on: `{forms, at}`, `at` the
    pages of each. One left beside those that are ruled on is no question, nor is a capital."""
    from .marks import gt_conflicts
    folds: dict[str, dict[str, list[str]]] = {}
    for r in gt_conflicts(root)["conflict"]:
        if not r["exempt"]:
            folds.setdefault(r["fold"], {}).setdefault(I._nfd(r["form"]), []).append(r["ref"])
    return [{"forms": [*at], "at": at} for at in folds.values()
            if len({f.casefold() for f in at}) > 1]


def pictures(root: Path, refs: list[str]) -> list[dict]:
    """Every picture a page is served with: `{on, n, caption, path}`."""
    from . import figures as F
    out = []
    for ref in sorted({*F.fig_refs(root)} & {*refs} if refs else F.fig_refs(root),
                      key=parse_ref):
        for f in F.figure_boxes(ref, root):
            for z in f["zone_ids"]:
                key = F.zone_suffix(z)
                path, _ = F.crop_source(ref, key, root)
                if path.exists():
                    out.append({"on": f"{ref}/{key}", "n": f["n"] or "",
                                "caption": f["caption"], "path": str(path)})
    return out


def lexicon(root: Path) -> list[tuple[str, str]]:
    """What the lexicon says of each word it says anything of, `(form, as a reader has it)`,
    **those said alike together**: the odd one out is then plain. A word of the book's own
    prose has a row and is in no lexicon."""
    from . import rulings as U
    ruled, prose = U.languages(root), U.not_native(root)
    out = []
    for form, m in U.dictionary(root).items():
        if form in prose or not (form in ruled or U.is_phrase(form)):
            continue
        says = " — ".join(p for p in (U.in_quotes(m.gloss), U.described(m.description)) if p)
        if says or m.remark:
            of = f"{m.tags} of {m.word}: " if m.tags and m.word else ""
            out.append((m.description, form, of + says
                        + (f"\n  - note: {' '.join(m.remark.split())}" if m.remark else "")))
    return [(form, says) for _, form, says in sorted(out)]


def _differs(root: Path, form: str, w) -> str:
    """What a dictionary has for a word, and which letter is not this book's."""
    there = "; ".join(f"{e.book} `{e.form}`: “{e.russian}”" + (f" ({e.english})" if e.english else "")
                      for e in w.entries[:3])
    return (f"`{keyed(form, root)}`: {w.ours} here, {w.theirs} there"
            f"{'' if w.sense else ', the meanings not compared'}. {there}")


def _linked(root: Path, refs: list[str], tick=None) -> list[tuple[str, list[dict]]]:
    from .entities import load as entries
    from .entities import occurrences
    store = entries(root)
    got = occurrences(sorted(store), refs, store, root, tick=tick)
    return [(i, [{"id": i, **{c: r[c] for c in ("ref", "before", "text", "after")}}
                 for r in got[i]["linked"]]) for i in got if got[i]["linked"]]


# --- cutting a round ---------------------------------------------------------------------

def cut(root: Path, id_: str, what: str, refs: list[str], by: str, full: bool = False,
        tick=None) -> dict:
    """The round's batches as they would be dealt out, writing nothing. `full` asks for the
    pages to be read whole against the scan."""
    batches: list[dict] = []
    if what == "pages":
        runs = _runs(root, refs, tick)
        batches = [{"asks": run} for run in (_gathered(runs) if full else runs)]
    elif what == "spelling":
        rows = Q.ask(root, refs, ("spelling",), tick)["spelling"]
        batches = [{"asks": [r["token"] for r in rows[i:i + WORDS]]}
                   for i in range(0, len(rows), WORDS)] or [{"asks": []}]
        batches[-1]["two_ways"] = [t for t in two_ways(root)
                                   if {r for at in t["at"].values() for r in at} & {*refs}]
        batches = [b for b in batches if b["asks"] or b.get("two_ways")]
    elif what == "dictionaries":
        from .dictionaries import differing
        rows = differing(root)
        batches = [{"asks": [form for form, _ in rows[i:i + LOOKS]],
                    "says": [_differs(root, *r) for r in rows[i:i + LOOKS]]}
                   for i in range(0, len(rows), LOOKS)]
    elif what == "links":
        for ident, links in _linked(root, refs, tick):
            for row in links:
                size = sum(len(v) for v in row.values())
                if not batches or batches[-1]["letters"] + size > CHARS:
                    batches.append({"asks": [], "links": [], "letters": 0})
                b = batches[-1]
                if ident not in b["asks"]:
                    b["asks"].append(ident)
                b["links"].append(row)
                b["letters"] += size
    elif what == "names":
        from .shortfalls import names
        for r in names(root, refs, tick):
            size = sum(len(text) for _, text in r["at"][:MISSED])
            if not batches or batches[-1]["letters"] + size > CHARS:
                batches.append({"asks": [], "names": [], "letters": 0})
            b = batches[-1]
            b["asks"].append(r["said"])
            b["names"].append(r)
            b["letters"] += size
    elif what == "lexicon":
        for form, says in lexicon(root):
            size = len(form) + len(says)
            if not batches or batches[-1]["letters"] + size > CHARS:
                batches.append({"asks": [], "says": [], "letters": 0})
            b = batches[-1]
            b["asks"].append(form)
            b["says"].append(says)
            b["letters"] += size
    else:
        rows = pictures(root, refs)
        batches = [{"asks": [r["on"] for r in rows[i:i + PICTURES]],
                    "pictures": rows[i:i + PICTURES]} for i in range(0, len(rows), PICTURES)]
    return {"round": id_, "what": what, "by": by, "refs": refs, "full": full, "batches": [
        {"id": f"{what}-{n:02}", "agent": WHAT[what], **b} for n, b in enumerate(batches, 1)]}


def queue(root: Path, cut_: dict) -> None:
    """Open the round, for its rulings to name, and keep its batches."""
    if (folder(root, cut_["round"]) / "queue.json").exists():
        raise NoRound(f"round {cut_['round']} is queued already: name another")
    db.set_round(root, cut_["round"], what=f"the finished edition gone through: {cut_['what']}")
    R.queue(root, cut_, DIR)


# --- handing a batch over ----------------------------------------------------------------

def claim(root: Path, id_: str, batch: str = "") -> dict | None:
    """Take the round's next batch, or the one named, and write out what its agent reads; None
    where every batch is taken, or that one is."""
    round_ = load(root, id_)
    for b in round_["batches"]:
        if batch in ("", b["id"]) and take(folder(root, id_) / "claims" / b["id"]):
            stem = f"{id_}-{b['id']}"
            FILES.mkdir(parents=True, exist_ok=True)
            at = FILES.absolute()
            read, write = at / f"{stem}.md", at / f"{stem}.good.md"
            text, look = _WRITTEN[round_["what"]](root, round_, b, stem)
            read.write_text(I._nfd(text), encoding="utf-8")
            return {"batch": b["id"], "agent": b["agent"], "name": f"{id_}/{b['id']}",
                    "by": round_["by"], "read": str(read),
                    **({"write": str(write)} if round_["what"] in ASKED_EACH else {}),
                    "look": look}
    return None


def _entries_file(root: Path, id_: str) -> Path:
    """The entries a link may lead to, a line a class, for the whole round: `entity list` is
    longer than a command may print."""
    from . import entities as E
    by: dict[str, list[str]] = {}
    for i, e in sorted(E.load(root).items()):
        cls, slug = E.split_id(i)
        name = keyed(e["canonical"], root)
        by.setdefault(cls, []).append(
            slug if name.casefold().replace(" ", "-") == slug else f"{slug} ({name})")
    at = FILES.absolute() / f"{id_}-entries.md"
    # DeepSeek's `read` cuts a line at 2,000 characters, and a class ran to 7,000.
    at.write_text(I._nfd("\n\n".join(
        textwrap.fill(f"{c}: {', '.join(s)}", 1000, break_long_words=False,
                      break_on_hyphens=False) for c, s in by.items())) + "\n",
                  encoding="utf-8")
    return at


def _pages_file(root: Path, round_: dict, b: dict, _stem: str) -> tuple[str, list[str]]:
    from . import proof_page as P
    from .generate import text_neighbour
    from .lines import raster_path
    refs, look = b["asks"], []
    out = [f"# Pages {' '.join(refs)}\n"]
    if round_["full"]:
        out.append("**Read these pages in full, each line against the scan.**\n")
    out.append(f"Every entry there is: {_entries_file(root, round_['round'])}\n")

    def around(ref: str | None, which: int, says: str) -> None:
        if ref and (lines := P.blocks(ref, root)):
            text = [ln for ln in lines if not ln.startswith(P.ASIDE)] or lines
            out.append(f"({says}, {ref}, for the sense: not yours) {text[which]}\n")
    for n, ref in enumerate(refs):
        before = text_neighbour(ref, root, -1)
        if not n or before != refs[n - 1]:
            if n:
                around(text_neighbour(refs[n - 1], root, 1), 0, "the page after begins")
            around(before, -1, "the page before ends")
        try:
            scan = str(raster_path(ref, root).absolute())
            look.append(scan)
        except FileNotFoundError:
            scan = f"no scan here ({ref})"
        folio = P.folio(ref, root)
        out.append(f"## {ref}{f', printed page {folio}' if folio else ''}\nscan: {scan}\n")
        out += [f"{ln}\n" for ln in P.blocks(ref, root)]
    around(text_neighbour(refs[-1], root, 1), 0, "the page after begins")
    if not round_["full"]:
        out += _said(root, refs)
    return "\n".join(out), look


def _said(root: Path, refs: list[str]) -> list[str]:
    """What is filed on these pages already, open or closed."""
    rows = I.listed(root, {*refs}, ())
    if not rows:
        return []
    mine = [f"#{x['id']}" for x in rows if x["by"] == "ed" and x["state"] == I.OPEN]
    out = ["# Filed on these pages already\n", "None of it is to be filed again. " + (
        f"The editor's own, {', '.join(mine)}, {'are' if len(mine) > 1 else 'is'} open: look into "
        f"{'each' if len(mine) > 1 else 'it'} and reply.\n" if mine else
        "None of it waits for you: the editor has no open issue here.\n")]
    for x in rows:
        whose = "the editor's" if x["by"] == "ed" else "an agent's"
        state = x["state"] + (f": {x['why']}" if x["why"] else "")
        out.append(f"- #{x['id']} ({whose}, {state}) {x['ref']} "
                   + (f"“{keyed(x['quote'], root)}” " if x["quote"] else f"{x['target']} ")
                   + f"[{x['kind']}] {keyed(x['says'], root)}"
                   + (f" Should read: {keyed(x['reads'], root)}" if x["reads"] else ""))
        out += [f"  - {n['by']}: {keyed(n['text'], root)}" for n in x["notes"]]
    return [*out, ""]


def _standing(root: Path, words: set[str], lines: bool = False) -> dict[str, list[str]]:
    """`{word: the first places it stands at}`, each its page, with `lines` its place for
    `reading zoom` (`12@40`), and the words round it."""
    from .detectors import EDGE_PUNCT
    from .search import passages
    out: dict[str, list[str]] = {w: [] for w in words}
    for p in passages(root):
        for i, w in enumerate(p["words"]):
            if (got := out.get(I._nfd(w).strip(EDGE_PUNCT))) is None or len(got) >= PLACES:
                continue
            n = i
            for at in p["at"]:
                if n < at[-1]:
                    break
                n -= at[-1]
            said = [*p["words"][max(0, i - 9):i], f"**{w}**", *p["words"][i + 1:i + 9]]
            got.append(at[0] + (f" {_spot(root, *at[:2], w)}" if lines else "") + ": " + " ".join(said).replace(f"**{w}**", _bold(w)))
    return out


def _spot(root: Path, ref: str, line: int | str, word: str) -> str:
    from .doubts import page_line
    from .strips import place
    if not isinstance(line, int):
        return str(line)                    # a caption's, which has no line of its own
    return place(str(line), page_line(ref, line, root).get("text") or "", word)


def _bold(word: str) -> str:
    """The word set off from the marks at its ends."""
    from .detectors import EDGE_PUNCT
    core = word.strip(EDGE_PUNCT)
    a, _, z = word.partition(core)
    return f"{a}**{core}**{z}"


def _spelling_file(root: Path, _round: dict, b: dict, _stem: str) -> tuple[str, list[str]]:
    two = b.get("two_ways") or []
    at = _standing(root, {*b["asks"], *(f for t in two for f in t["forms"])})
    out = [f"# {len(b['asks'])} words no dictionary has\n"]
    for w in b["asks"]:
        out.append(f"- `{keyed(w, root)}` " + " / ".join(keyed(s, root) for s in at[w]))
    if two:
        out += ["", "# Words the book has two ways\n",
                "Each is a word of its own language in two spellings. Only the scan can say "
                "which places are misread: file an issue on every place of the rarer one."]
        for t in two:
            out.append("- " + " and ".join(
                f"`{keyed(f, root)}` (on {', '.join(dict.fromkeys(t['at'][f]))})"
                for f in t["forms"]))
            out += [f"  - {keyed(s, root)}" for f in t["forms"] for s in at[f]]
    return "\n".join(out) + "\n", []


def _dictionaries_file(root: Path, _round: dict, b: dict, _stem: str) -> tuple[str, list[str]]:
    at = _standing(root, {*b["asks"]}, lines=True)
    out = [f"# {len(b['asks'])} words the dictionaries have with another letter\n"]
    for form, says in zip(b["asks"], b["says"], strict=True):
        out += [f"- {says}", *(f"  - {keyed(s, root)}" for s in at[form])]
    return "\n".join(out) + "\n", []


def _links_file(root: Path, _round: dict, b: dict, _stem: str) -> tuple[str, list[str]]:
    from .detectors import EDGE_PUNCT
    from .entities import load as entries
    store, out, now = entries(root), [f"# {len(b['links'])} links, by entry"], ""
    for r in b["links"]:
        if r["id"] != now:
            now = r["id"]
            e = store.get(now) or {}
            gloss = " ".join((e.get("gloss") or e.get("description") or "").split())
            out.append(f"\n## {now}: {e.get('canonical') or e.get('name') or ''}\n"
                       f"{keyed(gloss, root)[:400]}\n")
        close = "" if r["after"][:1] in EDGE_PUNCT + "’'" else " "
        out.append(keyed(f"- {r['ref']}: {r['before']} **{r['text']}**{close}{r['after']}",
                         root))
    return "\n".join(out) + "\n", []


def _names_file(root: Path, round_: dict, b: dict, _stem: str) -> tuple[str, list[str]]:
    out = [f"# {len(b['names'])} names the links miss\n",
           f"Every entry there is: {_entries_file(root, round_['round'])}"]
    says = {"short": "A link on part of a longer name", "bare": "A name with no link"}
    now = ""
    for r in b["names"]:
        if r["kind"] != now:
            now = r["kind"]
            out.append(f"\n# {says[now]}\n")
        n = r["places"]
        out.append(keyed(f"## {r['said']}: {n} place{'s' * (n > 1)}, {', '.join(r['ids'])}"
                         + (f"; a link {r['linked']} times" if now == "bare" else ""), root))
        out += [keyed(f"- {where}: {text}", root) for where, text in r["at"][:MISSED]]
        if n > MISSED:
            rest = Counter(w for w, _ in r["at"][MISSED:])
            out.append("- and on " + ", ".join(rest))
    return "\n".join(out) + "\n", []


def _lexicon_file(root: Path, _round: dict, b: dict, _stem: str) -> tuple[str, list[str]]:
    out = [f"# {len(b['asks'])} words of the lexicon, those said alike together\n"]
    out += [f"- `{keyed(form, root)}` {keyed(says, root)}"
            for form, says in zip(b["asks"], b["says"], strict=True)]
    return "\n".join(out) + "\n", []


def _pictures_file(root: Path, _round: dict, b: dict, stem: str) -> tuple[str, list[str]]:
    rows, out, look = b["pictures"], ["# Pictures and their captions\n"], []
    for n in range(0, len(rows), SHEET):
        some = rows[n:n + SHEET]
        path = FILES.absolute() / f"{stem}-{n // SHEET + 1:02}.png"
        _sheet(some, path)
        look.append(str(path))
        out.append(f"## {look[-1]}\n")
        out += [f"- {r['on']}: {keyed(r['caption'], root) or 'no caption'}" for r in some]
        out.append("")
    return "\n".join(out), look


def _sheet(rows: list[dict], path: Path) -> None:
    """The pictures four in a row, each under its name, turned as the edition shows it."""
    from PIL import Image, ImageDraw, ImageFont

    from . import provenance
    from .figures import FONT_PATH, RASTER_VERSION
    side, top, across = 380, 34, 4
    sheet = Image.new("L", (across * side, -(-len(rows) // across) * (side + top)), 255)
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(FONT_PATH, 24)
    except OSError:
        font = ImageFont.load_default()
    for i, r in enumerate(rows):
        x, y = i % across * side, i // across * (side + top)
        with Image.open(r["path"]) as im:
            im = im.convert("L")
            im.thumbnail((side - 20, side - 20), Image.Resampling.LANCZOS)
            draw.text((x + 10, y + 4), r["on"], fill=0, font=font)
            sheet.paste(im, (x + 10, y + top))
        draw.rectangle((x, y, x + side - 1, y + side + top - 1), outline=170)
    sheet.save(path, pnginfo=provenance.png_meta(provenance.Producer(
        step="harness issue claim", label="pictures of the edition on a sheet", kind="rule",
        version=str(RASTER_VERSION), inputs={"first": rows[0]["on"], "last": rows[-1]["on"]})))


_WRITTEN = {"pages": _pages_file, "spelling": _spelling_file,
            "dictionaries": _dictionaries_file, "links": _links_file,
            "names": _names_file, "lexicon": _lexicon_file, "pictures": _pictures_file}


# --- a batch come back -------------------------------------------------------------------

def done(root: Path, name: str, commit: bool = False) -> dict:
    """A batch is finished: note it, and of the spellings take in the words its agent calls
    good. **Every word it was asked about is good or has an issue**, or none is taken."""
    id_, b = batch_of(root, name)
    what, rows, wrong = load(root, id_)["what"], [], []
    mine = [x for x in I.load(root) if x["round"] == name]
    if what in ASKED_EACH:
        rows, wrong = _good(root, id_, b, mine, "a word the dictionary lacks" if what == "spelling"
                            else "the scan shows it so, though the dictionaries have another letter")
        if wrong:
            raise NoRound("; ".join(wrong))
        got = db.write(root, {"as_printed": rows}, load(root, id_)["by"], id_,
                       commit=commit) if rows else {"errors": []}
        if got["errors"]:
            raise NoRound("; ".join(got["errors"]))
    if commit:
        (folder(root, id_) / "back" / b["id"]).touch()
    return {"batch": name, "filed": len(mine), "good": len(rows), "committed": commit}


def _good(root: Path, id_: str, b: dict, mine: list[dict], why: str
          ) -> tuple[list[dict], list[str]]:
    path = FILES / f"{id_}-{b['id']}.good.md"
    said: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        word, _, note = line.strip().removeprefix("- ").partition("|")
        if word := I._nfd(expand(word.strip().strip("`"), root).text):
            said[word] = " ".join(note.split()) or why
    asked = [I._nfd(w) for w in b["asks"]]
    two = [I._nfd(f) for t in b.get("two_ways") or () for f in t["forms"]]
    held = [I.letters(x["quote"]) for x in mine if x["quote"]]

    def filed(word: str) -> bool:
        return any(I.letters(word) in q for q in held)
    wrong = [f"{w}: the book has it two ways, and only the scan can say" for w in said
             if w in two]
    wrong += [f"{w}: was not asked about" for w in said if w not in asked and w not in two]
    wrong += [f"{w}: called both good and wrong" for w in said if w in asked and filed(w)]
    if left := [w for w in asked if w not in said and not filed(w)]:
        wrong.append(f"{len(left)} word(s) neither good nor filed: {', '.join(left[:20])}")
    if left := [" / ".join(t["forms"]) for t in b.get("two_ways") or ()
                if not any(filed(f) for f in t["forms"])]:
        wrong.append(f"the book has it two ways, and only the scan can say: file one of "
                     f"{'; '.join(left)}")
    return [{"line": "", "form": w, "note": n} for w, n in said.items()], wrong


def reconcile(root: Path, id_: str) -> list[dict]:
    """Each batch of a round: whether it is waiting, out or back, how many issues it filed,
    and how many of those nobody has settled."""
    mine = [x for x in I.load(root) if x["round"].startswith(f"{id_}/")]
    out = []
    for b in load(root, id_)["batches"]:
        when = folder(root, id_) / "claims" / b["id"]
        own = [x for x in mine if x["round"] == f"{id_}/{b['id']}"]
        out.append({"batch": b["id"], "state": R._state(root, id_, b["id"], DIR),
                    "claimed_at": when.read_text().strip()[:16] if when.exists() else "",
                    "asked": len(b["asks"]), "filed": len(own),
                    "open": sum(x["state"] == I.OPEN for x in own),
                    "first": b["asks"][0] if b["asks"] else "",
                    "last": b["asks"][-1] if b["asks"] else ""})
    return out


def unread(root: Path, id_: str) -> int:
    """The words a round's agents called good that nobody has read over."""
    return sum(r["review"] == db.UNREAD for r in db.in_round(root, id_).get("as_printed", ()))


def release(root: Path, id_: str) -> list[str]:
    return R.release(root, id_, DIR)


# --- the coordinator ---------------------------------------------------------------------

def to_settle(root: Path, by: str, id_: str = "") -> list[dict]:
    """The agents' open issues that `by` did not file, each with its line, what the second
    reader saw and who may settle it."""
    out, book = [], I.Book(root)
    for x in I.listed(root, None, (I.OPEN,), book=book):
        if x["by"] in ("ed", by) or (id_ and not x["round"].startswith(f"{id_}/")):
            continue
        out.append({
            "id": x["id"], "on": x["target"] if x["on"] != "words" else x["ref"],
            "kind": x["kind"], "words": x["quote"], "says": x["says"], "reads": x["reads"],
            "at": _around(book, x), "second": I.second(x),
            "settles": _whose(book, x),
            "by": x["by"], "again": x.get("again", False),
            "replies": [f"{n['by']}: {n['text']}" for n in x["notes"]
                        if not n["text"].startswith(I.SECOND)]})
    return sorted(out, key=lambda r: r["id"])


def _around(book: I.Book, x: dict) -> str:
    """The words with what stands either side of them now."""
    if x["on"] != "words" or (at := I.find(book.root, x["ref"], x["quote"], x["before"],
                                           x["after"], book)) is None:
        return ""
    for p in book.pages[at.ref]:
        n = 0
        for page, line, *_, many in p["at"]:
            if (page, line) == (at.ref, at.index):
                words = p["words"]
                first = at.words.split()[0]
                i = next((k for k in range(n, n + many) if words[k] == first), n)
                return " ".join(words[max(0, i - 12):i + len(at.words.split()) + 12])
            n += many
    return ""


def _whose(book: I.Book, x: dict) -> str:
    """Who may settle it. The editor's: a misreading, a picture, how a native word is spelled,
    the editor's own notes, and an entry or a word's card the editor approved."""
    if x["kind"] in ("misreading", "picture") or x["on"] in ("figure", "annotation"):
        return "the editor"
    if x["on"] == "entry":
        e = book.entries.get(x["target"])
        return "the editor" if e and e["review"] == "ed" else "you"
    if x["on"] == "word":
        from .rulings import dictionary
        row = dictionary(book.root).get(x["target"])
        return "the editor" if row and row.approved else "you"
    if x["kind"] in I.PRINTED and x["on"] == "words":
        from .doubts import is_native, page_line
        at = I.find(book.root, x["ref"], x["quote"], x["before"], x["after"], book)
        rec = (page_line(at.ref, at.index, book.root) if at and isinstance(at.index, int) else {})
        if is_native(I.in_question(x)[0], rec, book.root):
            return "the editor"
    return "you"


# --- the same pages read again -----------------------------------------------------------

def copy_of(root: Path) -> Path:
    return T.copy_of(root, "issues-twice")


def lay(refs: list[str], root: Path, by: str, tick=None) -> tuple[Path, str]:
    """A copy of the book that holds no issue, with a round over these pages in it, to be
    read in full against the scan: what it alone finds is what the pass misses."""
    from .layout import workspace_root
    root, copy = Path(root), copy_of(root)
    top, ws = T.top_of(copy, root), workspace_root(root)
    if top.exists():
        raise NoRound(f"{top} is laid out already: `issue twice --clear` when its issues "
                      "have been compared")
    if ws:
        T.link(ws, top, lambda n: n in (root.resolve().name, db.DIR))
    T.link(root, copy, lambda n: n in ("review", db.DIR))
    T.link(root / "review", copy / "review", lambda n: n.startswith("_"))
    db.copy_less(root, copy, [])
    id_ = f"full-{re.sub(r'[^\w.-]', '-', root.resolve().name)}"
    queue(copy, cut(copy, id_, "pages", [norm_ref(r) for r in refs], by, full=True, tick=tick))
    return copy, id_


def clear(root: Path) -> Path:
    """Take the copy away, links and all; nothing they point at."""
    from .layout import workspace_root
    top = T.top_of(copy_of(root), root)
    if not top.exists():
        raise NoRound("no copy is laid out")
    shutil.rmtree(top)
    if workspace_root(root):
        top.parent.rmdir()
    return top
