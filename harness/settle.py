"""A cheap reader's page set beside the draft it started from: `reading settle`.

DeepSeek mended more of the recognizer's lines than it spoiled, and the two seldom make one
mistake, so **what the two differ on is what gets checked** (`docs/decisions.md`). A third reader,
of another model and told nothing, is shown each such place alone, and two of the three decide it,
letter by letter.

**Where the two agree they may share a mistake**, since one started from the other. So every native
word is asked as well: each place of it, or the first where four lines or more have it spelled just so.

**What a rule settles is not asked**: a reader told no rule votes wrong on it. So quotation marks,
the dash of a range and the size of a capital are the reader's, who had the brief.

`marks` writes each question as a `doubt` of the line, which is what `reading blind` cuts a strip
of. `take` lays in what two of three saw and lists what is left, for somebody to look at on the scan.
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from . import judgements, strips
from .brief import native_lines
from .detectors import EDGE_PUNCT
from .dispatch import _drafted
from .keying import rules
from .paths import proposal_path
from .proposal_check import _notation_codepoints, _write_json, key_order
from .refs import norm_ref

DIFFER = "two readings differ here"
ONCE = "a native word, read once"
#: A form on so many lines is asked about where it first stands.
OFTEN = 4
#: Claude's credits for one blind reader, however few its places: ten took 224,832 for 231
#: places, most of it what each is told before it looks (2027-01-01).
CREDITS = 22_500
QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})
DASHES = str.maketrans(dict.fromkeys("–—−", "-"))
SMALL = str.maketrans("ᴀᴇɪʟᴏ", "aeilo")
EDGE = EDGE_PUNCT + "⁰¹²³⁴⁵⁶⁷⁸⁹—"


def _nfd(s: str | None) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFD", s or "")).strip()


def _bare(w: str) -> str:
    return w.strip(EDGE)


def places(mine: str, theirs: str) -> list[tuple[list[str], list[str], int]]:
    """`(mine, theirs, start)` for each stretch of words that differs, at most `strips.WORDS` of
    mine at a time, and never empty on either side: a strip is cut round a word that is there."""
    a, b, out = mine.split(), theirs.split(), []
    for tag, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if i == j or k == m:
            if i and k:
                i, k = i - 1, k - 1
            else:
                j, m = min(j + 1, len(a)), min(m + 1, len(b))
        for s in range(i, j, strips.WORDS):
            e = min(s + strips.WORDS, j)

            def at(x, i=i, j=j, k=k, m=m):
                return k + round((x - i) * (m - k) / max(j - i, 1))
            out.append((a[s:e], b[at(s):at(e)], s))
    return out


def _curled(s: str) -> str:
    """`Sk’aˊg` as `Skʼaˊg`: inside a word the curled mark is the letter (the editor, of Jesup
    Volume I), and a draft by a recognizer that has no such letter writes the quotation mark."""
    return re.sub(r"(\w[\u0300-\u036f˙ˊ]*)’(?=\w)", "\\1ʼ", s)


def dashes(s: str) -> str:
    """A dash after a stop or a colon with its spaces, `LANGUAGE. — The`, `as follows: —`: the
    editor's rule (`keying_spec.md` §2.11), where readers and drafts close it up as they please.
    Any other dash is spaced as printed, and left."""
    return re.sub(r"(?<=[.:]) ?— ?(?=(\S?))", lambda m: " — " if m[1] else " —", s)


def _ligature(s: str) -> str:
    return re.sub("Æ|AE", "E", re.sub("æ|ae", "e", s))


def ruled(mine: list[str], theirs: list[str]) -> bool:
    """Whether the two differ only in what a rule of the keying settles."""
    a, b = " ".join(mine), " ".join(theirs)
    if a.translate(QUOTES) == b.translate(QUOTES) or ("ʼ" in a and a == _curled(b)):
        return True
    # No recognizer here has the letter, and each writes the nearest: `ARCHEOLOGY` in every head.
    if re.search("[Ææ]", a) and not re.search("[Ææ]", b) and _ligature(a) == _ligature(b):
        return True
    if re.search(r"\d", a) and a.translate(DASHES) == b.translate(DASHES):
        return True
    if "—" in a and dashes(a) == dashes(b):
        return True
    # A word or a numeral in small capitals: keyed as capitals, and the draft has some small.
    return (a.isascii() and len(a) == len(b)
            and a.translate(SMALL).casefold() == b.translate(SMALL).casefold()
            and all(x == y or x.isupper() for x, y in zip(a, b, strict=True)))


def once(text: str, at: int, n: int) -> str:
    """The `n` words at `at` with as many beside them as name one place on the line."""
    w, lo, hi = text.split(), at, at + n
    while text.casefold().count(" ".join(w[lo:hi]).casefold()) > 1 and hi - lo < len(w):
        lo, hi = (lo - 1, hi) if lo else (lo, hi + 1)
    return " ".join(w[lo:hi])


def heads(ref: str, root: Path) -> set[int]:
    """The lines of the page's running head."""
    from .lines import alto_for_lines, page_lines
    f = alto_for_lines(ref, root, "mz/ocr")
    return {r["index"] for r in page_lines(f, root, ref=ref)
            if r.get("zone") == "RunningTitleZone"} if f.exists() else set()


def disputes(ref: str, lines: dict, root: Path) -> list[dict]:
    """Where the reading and the draft part, and no rule says which: `{line, form, mine, theirs,
    at}`. Of a running head only its number is asked: its words are on every page."""
    draft, out, head = _drafted(ref, root), [], heads(ref, root)

    def settled(k: str, m: list[str], t: list[str]) -> bool:
        return ruled(m, t) or (int(k) in head and not re.search(r"\d", " ".join((*m, *t))))
    for k in sorted(lines, key=int):
        mine, theirs = _nfd(lines[k].get("text")), _nfd(draft.get(int(k)))
        if mine and theirs and mine != theirs:
            out += [{"line": k, "form": once(mine, at, len(m)), "mine": m, "theirs": t, "at": at}
                    for m, t, at in places(mine, theirs) if not settled(k, m, t)]
    return out


def natives(lines: dict, root: Path) -> dict[str, list[int]]:
    """Where on each line its native words are: those its reader listed, and those that bear the
    notation."""
    marked = native_lines({int(k): _nfd(v.get("text")) for k, v in lines.items()}, root)
    out = {}
    for k, v in lines.items():
        listed = v.get("native") if isinstance(v.get("native"), str) else ""
        said = {_bare(x) for x in (*_nfd(listed).split(), *marked.get(int(k), ()))}
        at = [i for i, w in enumerate(_nfd(v.get("text")).split())
              if len(_bare(w)) > 1 and _bare(w) in said]
        if at:
            out[k] = at
    return out


def _load(ref: str, root: Path) -> tuple[str, dict]:
    src = proposal_path(ref, root).read_text(encoding="utf-8")
    doc = json.loads(src)
    judgements.unpacked(doc.get("lines", {}))
    return src, doc


def _doubts(rec: dict) -> dict:
    return rec.get("doubt") if isinstance(rec.get("doubt"), dict) else {}


def marks(refs: list[str], root: Path, commit: bool = False, tick=None) -> list[dict]:
    """Ask of these pages what wants asking: `{ref, differ, native, doubts}`, how many places of
    each. Asked again, it adds what is new and asks nothing twice."""
    from .parallel import ptrack
    refs = [norm_ref(r) for r in refs]
    pages = {r: _load(r, root) for r in refs}
    where = {r: natives(doc["lines"], root) for r, (_, doc) in pages.items()}
    often = Counter(w for r in refs for k, at in where[r].items()
                    for w in {_bare(_nfd(pages[r][1]["lines"][k]["text"]).split()[i])
                              for i in at})
    # What was asked the last time is asked already, wherever it stands.
    had = {_bare(w) for _, doc in pages.values() for v in doc["lines"].values()
           for form, why in _doubts(v).items() if why == ONCE for w in _nfd(form).split()}
    out = []
    for r in ptrack(refs, tick):
        src, doc = pages[r]
        lines, n, edits = doc["lines"], Counter(), []

        def ask(k, form, why, lines=lines, n=n, edits=edits):
            if form in _doubts(lines[k]) or form in (lines[k].get("as_printed") or {}):
                return
            lines[k]["doubt"] = {**_doubts(lines[k]), form: why}
            edits.append({"line": k, "from": None, "to": form})
            n[why] += 1
        own = sum(len(_doubts(v)) for v in lines.values())
        for d in disputes(r, lines, root):
            ask(d["line"], d["form"], DIFFER)
        for k in sorted(where[r], key=int):
            text = _nfd(lines[k]["text"])
            words, seen = text.split(), " ".join(
                [*map(_nfd, _doubts(lines[k])), *map(_nfd, lines[k].get("as_printed") or {})])
            asked = {_bare(x) for x in seen.split()}
            hit = [i for i in where[r][k] if _bare(words[i]) not in asked and not (
                often[_bare(words[i])] >= OFTEN and _bare(words[i]) in had)]
            while hit:
                i = j = hit[0]
                while j in hit and j - i < strips.WORDS:
                    had.add(_bare(words[j]))
                    j += 1
                hit = [h for h in hit if h >= j]
                ask(k, once(text, i, j - i), ONCE)
        if commit and edits:
            _write_json(proposal_path(r, root), doc, src,
                        {"by": "reading settle", "field": "doubt", "edits": edits})
        out.append({"ref": r, "differ": n[DIFFER], "native": n[ONCE], "doubts": own})
    return out


def prompts(refs: list[str], root: Path) -> list[str]:
    """Cut the strips of every place nobody has read over, and say what each blind reader is
    told: `strips.A_READER` places to a reader, over as many pages as that takes. The book is
    named by its whole path, since an agent starts wherever its dispatcher stands."""
    root, pages = Path(root).resolve(), []
    for r in refs:
        words = list({w["place"]: w for w in strips.kept(r, root) if w["agrees"] is None}.values())
        for i in range(0, len(words), strips.A_READER):
            part = words[i:i + strips.A_READER]
            sheets, _ = strips.write_blind(r, root, part)
            pages.append((r, part, sheets))
    return [strips.prompts(b, root) for b in packed(pages)]


def packed(pages: list[tuple]) -> list[list[tuple]]:
    """These `(ref, places, sheets)` told off to readers, the fullest first, each to the first
    reader with room. No reader has two lots of one page: a prompt names a page once."""
    out: list[list[tuple]] = []
    for x in sorted(pages, key=lambda x: -len(x[1])):
        for b in out:
            if (sum(len(y[1]) for y in b) + len(x[1]) <= strips.A_READER
                    and x[0] not in {y[0] for y in b}):
                b.append(x)
                break
        else:
            out.append([x])
    return out


# --------------------------------------------------------- what the third reader saw


#: `½` as it is keyed. A blind reader writes what the picture shows, and no rule of the keying.
FRACTIONS = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8", "⅜": "3/8",
             "⅝": "5/8", "⅞": "7/8", "⅕": "1/5", "⅖": "2/5", "⅗": "3/5", "⅘": "4/5", "⅙": "1/6"}


def _keyed(read: str) -> str:
    """What the blind reader saw as the book's keying writes it: `3½` as `3 1/2`, a range of
    numbers with the hyphen, the curled mark inside a word as the letter."""
    for c, f in FRACTIONS.items():
        read = re.sub(rf"(?<=\d){c}", f" {f}", read).replace(c, f)
    return _curled(re.sub(r"(?<=\d) ?[–—] ?(?=\d)", "-", read))


def _plain(s: str) -> str:
    return re.sub("[^0-9a-z]", "", re.sub("[\u0300-\u036f]", "", _nfd(s).translate(SMALL).casefold()))


def more(read: str, line: str) -> bool:
    """Whether the blind reader saw a word the line has nowhere. It is shown the words beside the
    one asked about too: `1895 4` for a line read `1895` is a figure its reader dropped
    (4-233 of Jesup Volume I)."""
    have = "".join(map(_plain, line.split()))
    return any((p := _plain(w)) and p not in have for w in read.split())


def _has(read: str, words: list[str]) -> bool:
    r, w = read.translate(QUOTES).split(), [x.translate(QUOTES) for x in words]
    return bool(w) and any(r[i:i + len(w)] == w for i in range(len(r) - len(w) + 1))


def two_of_three(read: str, mine: list[str], theirs: list[str]) -> list[str] | None:
    """The words as two of the three have them, letter by letter; None where the third reader
    saw what neither did."""
    r, n = _nfd(read).split(), len(mine)
    if len(theirs) != n or len(r) < n:
        return None

    def like(i: int) -> float:
        return sum(difflib.SequenceMatcher(None, x.casefold(), y.casefold(), autojunk=False).ratio()
                   for x, y in zip(r[i:i + n], mine, strict=True))
    at, out = max(range(len(r) - n + 1), key=like), []
    for x, a, b in zip(r[at:at + n], mine, theirs, strict=True):
        if x.translate(QUOTES) in (a.translate(QUOTES), b.translate(QUOTES)):
            out.append(a if x.translate(QUOTES) == a.translate(QUOTES) else b)
            continue
        letters = [c for c in a if c.upper() != c.lower()]      # `ʼ` is a letter with no capital
        if len(letters) > 1 and all(c.isupper() for c in letters):
            x = x.upper()                               # small capitals are keyed as capitals
        seen = [False] * len(x)
        for w in (a, b):
            for i, _, k in difflib.SequenceMatcher(None, x, w, autojunk=False).get_matching_blocks():
                seen[i:i + k] = [True] * k
        if not all(seen) or not min(len(a), len(b)) <= len(x) <= max(len(a), len(b)):
            return None
        out.append(x)
    return out


def follow(rec: dict, swaps: list[tuple[str, str]], root: Path) -> None:
    """What stands beside a line, after some of its words changed: the lists of its words, the
    codepoints it names, and the forms no longer printed there."""
    t, swap = _nfd(rec["text"]), {_bare(a): _bare(b) for a, b in swaps}
    # What its reader typed made another line than this one.
    rec.pop("as_typed", None)
    if isinstance(rec.get("native"), str):
        rec["native"] = " ".join(w for x in _nfd(rec["native"]).split()
                                 if (w := swap.get(x, x)) in t)
    for f in ("doubt", "as_printed", "misprint", "meaning", "language", "breakdown"):
        if isinstance(rec.get(f), dict):
            rec[f] = {k: v for a, v in rec[f].items() if (k := swap.get(a, a)) in t
                      # Called a misprint, and printed right after all.
                      and not (f == "misprint" and _nfd(v) in t
                               and k not in t.replace(_nfd(v), ""))}
        if f in rec and not rec[f]:
            del rec[f]
    named = set(_notation_codepoints(t, rules(root)))
    if named or "resolved" in rec:
        units = dict.fromkeys(u for u in re.findall(r"\w[\u0300-\u036f]*|[^\w\s]", t)
                              if any(ord(c) in named for c in u))
        said = [f"{u} = " + "+".join(c if c.isascii() else f"U+{ord(c):04X}" for c in u)
                for u in units if not u.isascii()]
        # A capital inside a word is asked for too, since it may be a small one of the notation.
        said += [f"{chr(c)} = U+{c:04X}" for c in sorted(named) if c < 128]
        rec["resolved"] = " | ".join(said)
        if not rec["resolved"]:
            del rec["resolved"]


def take(refs: list[str], root: Path, commit: bool = False, tick=None
         ) -> tuple[dict, list[dict]]:
    """Settle what the third reader has answered: how many each way, and what is left, `{ref,
    line, form, draft, blind, why}`. A doubt of the page's own reader is never cleared here."""
    from .parallel import ptrack
    n, left = Counter(), []
    for r in ptrack([norm_ref(r) for r in refs], tick):
        src, doc = _load(r, root)
        lines, edits = doc["lines"], []
        by: dict[str, list[dict]] = {}
        for d in disputes(r, lines, root):
            by.setdefault(d["line"], []).append(d)
        for k in sorted(lines, key=int):
            rec, text = lines[k], _nfd(lines[k].get("text"))

            def blind(form, rec=rec, text=text, k=k) -> str | None:
                got = (rec.get("second") or {}).get(strips.place(k, text, form).split("@")[1])
                return _keyed(_nfd(got["read"])) if got else None
            clear, swaps, words = [], [], text.split()
            # From the right, so that a change leaves the places still to come where they are.
            for d in sorted(by.get(k, ()), key=lambda d: -d["at"]):
                read, mine, theirs = blind(d["form"]), d["mine"], d["theirs"]
                a, b = (bool(read) and _has(read, w) for w in (mine, theirs))
                if a and b:
                    a, b = len(mine) >= len(theirs), len(theirs) > len(mine)
                mix = None if a or b or not read else two_of_three(read, mine, theirs)
                if mix == mine:
                    a = True
                elif mix:
                    b = True
                if (a or b) and more(read, f"{text} {' '.join(mix or theirs)}"):
                    a = b = False
                how = ("unread" if read is None else "reading" if a else
                       "draft" if b and not mix else "two of three" if b else "neither")
                n[how] += 1
                if a or b:
                    clear.append(d["form"])
                else:
                    left.append({"ref": r, "line": k, "form": d["form"], "draft": " ".join(theirs),
                                 "blind": read or "", "why": how})
                if b:
                    new = mix or theirs
                    words[d["at"]:d["at"] + len(mine)] = new
                    swaps += (zip(mine, new, strict=True) if len(mine) == len(new)
                              else [(" ".join(mine), " ".join(new))])
            for form, why in _doubts(rec).items():
                if why != ONCE:
                    continue
                read = blind(form)
                same = read is not None and _has(
                    " ".join(map(_bare, read.split())), [_bare(w) for w in form.split()])
                n["native, the same" if same else "native, unread" if read is None
                  else "native, otherwise"] += 1
                if same:
                    clear.append(form)
                else:
                    left.append({"ref": r, "line": k, "form": form, "draft": "", "blind": read or "",
                                 "why": "unread" if read is None else "a native word, otherwise"})
            # And what was asked though a rule settles it, by a rule written since.
            clear += [f for f, why in _doubts(rec).items() if why == DIFFER
                      and f not in {d["form"] for d in by.get(k, ())}]
            gone = [f for f in clear if _doubts(rec).get(f) in (DIFFER, ONCE)]
            was = rec["text"]
            if dashes(_nfd(was)) != _nfd(was) and not swaps:
                swaps, words = [("", "")], dashes(_nfd(was)).split()
            if gone or swaps:
                rec["doubt"] = {f: w for f, w in _doubts(rec).items() if f not in gone}
                if swaps:
                    rec["text"] = dashes(" ".join(words))
                    follow(rec, swaps, root)
                if not rec.get("doubt"):
                    rec.pop("doubt", None)
                edits.append({"line": k, "from": was, "to": rec["text"]})
        if commit and edits:
            _write_json(proposal_path(r, root), doc, src,
                        {"by": "reading settle --take", "field": "text", "edits": edits})
    return dict(n), sorted(left, key=lambda x: (x["ref"], key_order((x["line"], None))))


def seen(table: str, root: Path, commit: bool = False) -> list[dict]:
    """Settle what was left, by a look at the scan: a row a place, `REF LINE | FORM | WHAT IS
    PRINTED`, the last empty where the form stands as it is. Every row is checked before any
    is written: a form not on its line, or on it twice, is an error."""
    rows, docs = [], {}
    for n, x in enumerate(table.splitlines(), 1):
        if not x.strip() or x.startswith("#"):
            continue
        bare = x.strip()
        if bare.startswith("|"):                        # a table's own bars, either end
            bare = bare[1:].removesuffix("|")
        cells = [_nfd(c) for c in bare.split("|")]
        at = cells[0].split()
        if len(cells) != 3 or len(at) != 2:
            raise ValueError(f"row {n} is not `REF LINE | FORM | WHAT IS PRINTED`: {x.strip()}")
        ref, k, form, read = norm_ref(at[0]), at[1], cells[1], cells[2] or cells[1]
        if ref not in docs:
            docs[ref] = (*_load(ref, root), [])
        rec = docs[ref][1]["lines"].get(k)
        found = _nfd((rec or {}).get("text")).count(form)
        if not form or found != 1:
            raise ValueError(f"row {n}: `{form}` stands {found} times on {ref} line {k}")
        was = _nfd(rec["text"])
        rec["text"] = was.replace(form, read)
        # What was asked of this place is answered; its reader's own doubts are not ours.
        rec["doubt"] = {f: why for f, why in _doubts(rec).items()
                        if why not in (DIFFER, ONCE) or not (f in form or form in f)}
        if not rec["doubt"]:
            del rec["doubt"]
        if read != form:
            a, b = form.split(), read.split()
            follow(rec, list(zip(a, b, strict=True)) if len(a) == len(b) else [(form, read)], root)
        docs[ref][2].append({"line": k, "from": was, "to": rec["text"]})
        rows.append({"ref": ref, "line": k, "form": form,
                     "now": read if read != form else "(stands)"})
    if commit:
        for ref, (src, doc, edits) in docs.items():
            _write_json(proposal_path(ref, root), doc, src,
                        {"by": "reading settle --seen", "field": "text", "edits": edits})
    return rows
