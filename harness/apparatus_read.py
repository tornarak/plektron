"""What the book prints about itself, read by two agents: its Contents, its list of
illustrations, the works it cites, the key to its letters.

Each list is read whole by two readers at once, each in a copy of the book (`lay`) that holds
the scans and nothing anyone has made of them. Everything after rests on these few leaves, so
every list is read twice and none by sample. What a reader makes is a draft,
`review/_apparatus/NAME.json` and `NAME_second.json` (`docs/apparatus.md` has its shape);
`issues` is its gate and `differ` says where the two part.

`accept` puts the first reading into the store the edition has for such a list, marked as a
model's, with whatever the editor has answered laid over it. What the two make differently is
the editor's to settle (`asked`, `answer`) and holds nothing. `approve` is their yes to the
whole list, and takes the mark off.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from . import folios
from . import twice as T
from .atomic import write_atomic
from .langs import is_known
from .layout import px, repo_root, workspace_root
from .paths import review_dir, scan_for
from .refs import norm_ref, parse_ref
from .three_way import merge

LISTS = ("contents", "illustrations", "works", "alphabet")
FIELDS = {
    "contents": ("ref", "level", "number", "title", "page"),
    "illustrations": ("ref", "kind", "number", "caption", "page"),
    "works": ("ref", "text", "translation", "lang", "author", "title", "year", "place", "cited_as"),
    "alphabet": ("ref", "printed", "codepoints", "gloss", "box"),
}
#: What an entry says, which with its number is how two readings of it are matched.
SAYS = {"contents": "title", "illustrations": "caption", "works": "text",
        "alphabet": "printed"}
#: Fields that say where the reader looked and not what is printed.
UNCOMPARED = {"alphabet": ("box",)}
#: The files of `edition/` that answer what a reader is asked.
STORES = ("toc.json", "loi.json", "authorities.json", "alphabet.json", "runs.json")

DIR = Path("review/_apparatus")
DOC = Path(".claude/skills/read-apparatus/dispatch.md")
MARKERS = ("<!-- prompt:begin -->", "<!-- prompt:end -->")

_LEADERS = re.compile(r"(?:\s*\.){3,}\s*$")
_CODE = re.compile(r"U\+([0-9A-F]{4,6})")
_MISPRINT = re.compile(r".+ => .+", re.S)
#: The long rule a list of works sets for the author of the entry above.
_RULE = re.compile(r"^(\[?)\s*[—–-]{2,}[.,]?\s*")
_NUMBERS = re.compile(r"(\d+)(?:\s*[-–]\s*(\d+))?")


def draft_path(name: str, root: Path = Path("."), second: bool = False) -> Path:
    return Path(root) / DIR / f"{name}{'_second' if second else ''}.json"


def load(name: str, root: Path = Path("."), second: bool = False) -> dict | None:
    p = draft_path(name, root, second)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# --- the two copies -----------------------------------------------------------

def copies(name: str, root: Path) -> list[Path]:
    return [T.copy_of(root, f"apparatus-{name}-{n}") for n in (1, 2)]


def lay(name: str, refs: list[str], root: Path = Path(".")) -> list[Path]:
    """Lay out both readers' copies: the scans, the settings, and each leaf under its ruler."""
    from .dispatch import Unready
    from .leaves import write_grid
    root, refs = Path(root), [norm_ref(r) for r in refs]
    for second in (False, True):
        if draft_path(name, root, second).exists():
            raise Unready(f"{name}: read already, {draft_path(name, root, second)}. Delete both "
                          "readings to have it read again.")
    if [c for c in copies(name, root) if T.top_of(c, root).exists()]:
        raise Unready(f"{name}: being read. `harness apparatus reconcile {name}` says how far "
                      "it has got.")
    for r in refs:
        if not scan_for(r, root).exists():
            raise Unready(f"{r}: no raster in scans/. `harness scans extract` cuts them.")
    ws = workspace_root(root)
    for copy in copies(name, root):
        if ws:
            T.link(ws, T.top_of(copy, root), lambda n: n not in ("workspace.json", "config"))
        T.link(root, copy, lambda n: n not in ("project.json", "config", "scans", "data"))
        for r in refs:
            review_dir(r, copy).mkdir(parents=True)
            write_grid(r, copy)
        (copy / DIR).mkdir(parents=True)
        (copy / T.PAGES).write_text(json.dumps({"refs": refs}), encoding="utf-8")
    return copies(name, root)


def prompts(name: str, refs: list[str], root: Path = Path(".")) -> list[str]:
    """What each reader is sent: the same words but for whose copy it is. The crop is in it
    because it is the one size of the contract's that a book's resolution changes."""
    from .dispatch import template
    said = template(repo_root(), MARKERS, DOC)
    crop = f"{px(root, 1200)} by {px(root, 500)}"
    return [said.format(root=c, list=name, leaves=" ".join(map(norm_ref, refs)), crop=crop)
            for c in copies(name, root)]


def take(name: str, root: Path = Path(".")) -> list[dict]:
    """How each reader stands, `{reader, state, why}`; and once both are done, their drafts
    brought home and the copies removed."""
    root, out = Path(root), []
    for who, copy in zip(("first", "second"), copies(name, root), strict=True):
        at = copy / T.PAGES
        if not at.exists():
            done = draft_path(name, root, who == "second").exists()
            out.append({"reader": who, "state": "read" if done else "not sent", "why": ""})
            continue
        doc, dealt = load(name, copy), json.loads(at.read_text(encoding="utf-8"))["refs"]
        if doc is None:
            why = "no draft yet"
        else:
            errors = issues(name, copy)["errors"]
            if missed := [r for r in dealt if r not in (doc.get("refs") or ())]:
                errors.append(f"`refs` leaves out {' '.join(missed)}")
            why = "; ".join(errors)
        out.append({"reader": who, "state": "being read" if why else "read", "why": why})
    if all(r["state"] == "read" for r in out):
        for second, copy in enumerate(copies(name, root)):
            if not copy.exists():
                continue
            to = draft_path(name, root, bool(second))
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(draft_path(name, copy), to)
            top = T.top_of(copy, root)
            shutil.rmtree(top)                  # links and all; nothing they point at
            if workspace_root(root):
                top.parent.rmdir()
    return out


# --- the gate -----------------------------------------------------------------

def numbers(said: str) -> list[int]:
    """The numbers an entry of the list of illustrations stands for: `12`, `2-4`, `7, 9`."""
    out: list[int] = []
    for m in _NUMBERS.finditer(said or ""):
        lo, hi = int(m[1]), int(m[2] or m[1])
        out.extend(range(lo, hi + 1) if hi >= lo else [lo, hi])
    return out


def pages(said: str | None) -> list[folios.Key]:
    """The page numbers an entry gives, `83, 86, 87, 88` being four: a tale told in several
    places. Empty where there is none, or where any of them is no page number."""
    out = [folios.key(x) for x in (said or "").split(",")]
    return [k for k in out if k is not None] if None not in out else []


def _wrong(name: str, e: dict, refs: list[str], root: Path) -> list[str]:
    """What is wrong with one entry by itself."""
    out = [f"no `{k}`" for k in FIELDS[name] if k not in e]
    out += [f"`{k}` is no field of it" for k in e if k not in (*FIELDS[name], "misprint")]
    if out:
        return out
    if e["ref"] not in refs:
        out.append(f"`ref` {e['ref']} is not one of the leaves read")
    if not (isinstance(e[SAYS[name]], str) and e[SAYS[name]].strip()):
        out.append(f"`{SAYS[name]}` is empty")
    if "misprint" in e and not _MISPRINT.fullmatch(str(e["misprint"])):
        out.append("`misprint` is `printed => right`")
    if name in ("contents", "illustrations"):
        if e["page"] is not None and (not isinstance(e["page"], str) or not pages(e["page"])):
            out.append(f"`page` {e['page']!r} is no page number")
        if e["number"] is not None and not isinstance(e["number"], str):
            out.append("`number` is a string, as printed, or null")
    if name == "contents" and (type(e["level"]) is not int or not 0 <= e["level"] <= 4):
        out.append("`level` is a whole number, 0 to 4")
    if name == "illustrations" and e["kind"] not in ("figure", "plate"):
        out.append("`kind` is figure or plate")
    if name == "works":
        if not (isinstance(e["cited_as"], list) and all(isinstance(c, str) for c in e["cited_as"])):
            out.append("`cited_as` is a list of names")
        if not is_known(e["lang"]):
            out.append(f"`lang` {e['lang']!r} is no code of harness/langs.py")
    if name == "alphabet":
        out += _wrong_letter(e, root)
    return out


def _wrong_letter(e: dict, root: Path) -> list[str]:
    from PIL import Image
    out, codes = [], e["codepoints"]
    if e["printed"] != "?" or codes:
        ok = isinstance(codes, list) and all(_CODE.fullmatch(str(c)) for c in codes)
        said = "".join(chr(int(c[2:], 16)) for c in codes) if ok else ""
        if not said or unicodedata.normalize("NFD", said) != unicodedata.normalize(
                "NFD", str(e["printed"])):
            out.append("`codepoints` are not those of `printed`: [\"U+0072\", \"U+0323\"]")
    try:
        x0, y0, x1, y1 = map(int, e["box"])
        with Image.open(scan_for(e["ref"], root)) as im:
            good = 0 <= x0 < x1 <= im.width and 0 <= y0 < y1 <= im.height
    except (TypeError, ValueError, OSError):
        good = False
    if not good:
        out.append("`box` is no x0, y0, x1, y1 on the leaf")
    return out


def _disordered(entries: list[dict]) -> list[str]:
    """Where a list's page numbers go back. A Contents a later part of the book prints for
    itself begins again, `_under_parts`."""
    out, before = [], None
    for i, e in entries:
        if not (k := pages(e["page"])):
            continue
        if before and parse_ref(e["ref"])[0] != parse_ref(before["ref"])[0]:
            before = None
        if (before and folios.order(k[0]) < folios.order(pages(before["page"])[0])
                and "misprint" not in e and "misprint" not in before):
            out.append(f"entry {i}: page {e['page']} after page {before['page']}. Look again; "
                       "if it is printed so, say so in `misprint`")
        before = e
    return out


def boxed(root: Path) -> set[int]:
    """The figure numbers the book's leaves were found to have, empty where none is read."""
    from . import figures as F
    return {n for r in F.page_refs(root) for f in F.figure_boxes(r, root)
            for n in numbers(str(f["n"] or ""))}


def issues(name: str, root: Path = Path("."), second: bool = False) -> dict:
    """`{errors, warnings}`: what makes a draft no reading of its list, and what to look at."""
    doc, errors, warnings = load(name, root, second), [], []
    if not isinstance(doc, dict) or not isinstance(doc.get("entries"), list) \
            or not isinstance(doc.get("refs"), list) or doc.get("list") != name:
        return {"errors": [f"a draft is {{\"list\": \"{name}\", \"refs\": [], \"entries\": [], "
                           "\"notes\": []}"], "warnings": []}
    entries, refs = doc["entries"], doc["refs"]
    if name == "alphabet" and not (isinstance(doc.get("says"), list) and all(
            isinstance(x, dict) and set(x) == {"ref", "text"} for x in doc["says"])):
        errors.append("`says` is a list of {\"ref\", \"text\"}: each sentence that defines "
                      "no one letter")
    for i, e in enumerate(entries, 1):
        wrong = _wrong(name, e, refs, Path(root)) if isinstance(e, dict) else ["is no entry"]
        errors += [f"entry {i}: {w}" for w in wrong]
    if errors:
        return {"errors": errors, "warnings": []}
    held = {e["ref"] for e in entries}
    errors += [f"{r}: no entry stands on it" for r in refs if r not in held]
    said = list(enumerate(entries, 1))
    if name == "contents":
        errors += _disordered(said)
        seen, last = set(), {}
        for i, e in said:
            last[e["level"]] = i
            parent = max((n for lv, n in last.items() if lv < e["level"]), default=0)
            at = (e["level"], parent, _norm(e["title"]))
            if at in seen:
                warnings.append(f"entry {i}: a second {e['title']!r} beside the first")
            seen.add(at)
    if name == "illustrations":
        for kind in ("figure", "plate"):
            errors += _disordered([(i, e) for i, e in said if e["kind"] == kind])
        have = boxed(Path(root))
        if have:
            listed = {n for e in entries if e["kind"] == "figure" for n in numbers(e["number"])}
            warnings += [f"figure {n}: listed, and no leaf has it" for n in sorted(listed - have)]
            warnings += [f"figure {n}: on a leaf, and not listed" for n in sorted(have - listed)]
    return {"errors": errors, "warnings": warnings}


# --- two readings side by side ------------------------------------------------

def _norm(v) -> str:
    """A value as two readings are compared by: leaders, spacing and letter form aside."""
    if v is None:
        return ""
    if isinstance(v, list):
        return ", ".join(_norm(x) for x in v)
    return _LEADERS.sub("", " ".join(unicodedata.normalize("NFD", str(v)).split()))


def _key(name: str, e: dict) -> tuple[str, str]:
    """An entry's number and what it says. Two readers may see one letter as two characters, so
    a letter is known by what the key says of it, the character standing for its number."""
    if name == "alphabet":
        return _norm(e["printed"]), _norm(e["gloss"])
    return _norm(e.get("number")), _norm(e.get(SAYS[name]))


def _alike(name: str, a: dict, b: dict) -> float:
    (n, x), (m, y) = _key(name, a), _key(name, b)
    return SequenceMatcher(None, x, y, autojunk=False).ratio() + (.5 if n and n == m else 0)


def _matched(name: str, a: list[dict], b: list[dict]) -> list[tuple[int | None, int | None]]:
    """Which entry of one reading is which of the other, in order: the pairing whose entries
    are together most alike, an entry with nothing like it standing alone."""
    n, m = len(a), len(b)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    like = [[0.0] * m for _ in range(n)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            s = _alike(name, a[i], b[j])
            like[i][j] = s if s >= .6 else 0.0
            best[i][j] = max(best[i + 1][j], best[i][j + 1],
                             best[i + 1][j + 1] + like[i][j] if like[i][j] else 0.0)
    out, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and like[i][j] and best[i][j] == best[i + 1][j + 1] + like[i][j]:
            out.append((i, j))
            i, j = i + 1, j + 1
        elif i < n and (j == m or best[i][j] == best[i + 1][j]):
            out.append((i, None))
            i += 1
        else:
            out.append((None, j))
            j += 1
    return out


def pairs(name: str, a: list[dict], b: list[dict]) -> list[tuple[int | None, int | None]]:
    """`_matched`, over what is left once the entries both readings have alike are paired."""
    out: list[tuple[int | None, int | None]] = []
    sm = SequenceMatcher(None, [_key(name, e) for e in a], [_key(name, e) for e in b],
                         autojunk=False)
    for tag, i0, i1, j0, j1 in sm.get_opcodes():
        if tag == "equal":
            out += list(zip(range(i0, i1), range(j0, j1), strict=True))
        else:
            out += [(None if i is None else i0 + i, None if j is None else j0 + j)
                    for i, j in _matched(name, a[i0:i1], b[j0:j1])]
    return out


def shown(name: str, e: dict) -> str:
    """An entry on one line, for a question about the whole of it."""
    return " | ".join(filter(None, (_norm(e.get(k)) for k in FIELDS[name] if k != "ref")))


def differ(name: str, a: dict, b: dict) -> list[dict]:
    """Where two readings part: `{item, field, first, second}`. `item` is the entry's place in
    the first, or `+N`, its place in the second, for one the first lacks."""
    out = []
    for i, j in pairs(name, a["entries"], b["entries"]):
        if i is None or j is None:
            x = a["entries"][i] if j is None else b["entries"][j]
            out.append({"item": str(i + 1) if j is None else f"+{j + 1}", "field": "entry",
                        "first": shown(name, x) if j is None else "",
                        "second": "" if j is None else shown(name, x)})
            continue
        x, y = a["entries"][i], b["entries"][j]
        for k in (*FIELDS[name], "misprint"):
            if k not in UNCOMPARED.get(name, ()) and _norm(x.get(k)) != _norm(y.get(k)):
                out.append({"item": str(i + 1), "field": k, "first": _norm(x.get(k)),
                            "second": _norm(y.get(k))})
    said = [_norm([s.get("text") for s in d.get("says") or ()]) for d in (a, b)]
    if said[0] != said[1]:
        out.append({"item": "says", "field": "text", "first": said[0], "second": said[1]})
    return out


# --- a reading beside a store the book has already ----------------------------

def _stored(name: str, root: Path) -> list[dict]:
    """The book's own list as entries of a draft."""
    def doc(f):
        p = Path(root) / "edition" / f
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if name == "contents":
        return [{"ref": e.get("ref"), "level": e.get("level"),
                 "number": e.get("number") or (e.get("chapter") if e.get("level") == 1 else None),
                 "title": e.get("title"), "page": e.get("page_start")}
                for e in doc("toc.json").get("entries") or ()]
    if name == "illustrations":
        d = doc("loi.json")
        return [{"ref": e["ref"], "kind": e["kind"],
                 "number": e.get("number") or _run(e["numbers"]), "caption": e["caption"],
                 "page": e.get("folio") or e.get("opposite_folio")}
                for e in (*(d.get("figures") or ()), *(d.get("plates") or ()))]
    if name == "works":
        def said(e, kind):
            # The store says of a rule that it was there, and leaves it out of the words.
            rule = "——— " if e.get("author_printed") == "rule" else ""
            return " ".join(re.sub(r"^(\[?)", rf"\1{rule}", p["text"]) for p in e["printed"]
                            if p["kind"] == kind) or None
        return [{"ref": e.get("ref"), "text": said(e, "entry"),
                 "translation": said(e, "translation"), "lang": e.get("lang"), "author": e.get("author"), "title": e.get("title"),
                 "year": e.get("year"), "place": e.get("place"),
                 "cited_as": [", ".join(filter(None, (c["name"], c.get("volume"))))
                              for c in e.get("cited_as") or ()]}
                for e in doc("authorities.json").get("authorities") or ()]
    raise ValueError("an alphabet is set beside no store: its letters are the editor's to rule")


def _run(ns: list[int]) -> str:
    return str(ns[0]) if len(ns) == 1 else (
        f"{ns[0]}-{ns[-1]}" if ns == list(range(ns[0], ns[-1] + 1)) else ", ".join(map(str, ns)))


def against_store(name: str, root: Path = Path(".")) -> list[dict]:
    """Each reading beside what `edition/` holds of the same leaves: `differ`'s rows with the
    reader first, `second` being the store's."""
    out = []
    for who in ("first", "second"):
        doc = load(name, root, who == "second")
        if doc is None:
            continue
        have = {"entries": [e for e in _stored(name, root) if e["ref"] in doc["refs"]]}
        out += [{"reader": who, **row} for row in differ(name, doc, have)]
    return out


# --- the editor's answers -----------------------------------------------------

def answers_path(name: str, root: Path = Path(".")) -> Path:
    return Path(root) / DIR / f"{name}_answers.json"


def _both(name: str, root: Path) -> str:
    """What the answers are answers to: these two readings and no others."""
    h = hashlib.sha256()
    for second in (False, True):
        h.update(draft_path(name, root, second).read_bytes())
    return h.hexdigest()


def answers(name: str, root: Path = Path(".")) -> dict:
    """`{item: {field: value} | {"right": true} | {"gone": true}}`."""
    p = answers_path(name, root)
    if not p.exists():
        return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    if doc["of"] != _both(name, root):
        raise ValueError(f"{p} answers another reading of this list. Delete it, or put the "
                         "readings it answers back from git")
    return doc["items"]


def _sound(name: str, root: Path) -> tuple[dict, dict]:
    """Both readings, or a refusal saying what stands in the way."""
    docs = []
    for who in ("first", "second"):
        doc = load(name, root, who == "second")
        if doc is None:
            raise ValueError(f"{name}: no {who} reading. A list goes in on two "
                             f"(`harness apparatus queue {name} PP-NNN …`)")
        if errors := issues(name, root, who == "second")["errors"]:
            raise ValueError(f"{name}: the {who} reading is not sound: {'; '.join(errors)}")
        docs.append(doc)
    return docs[0], docs[1]


def ruled(said: dict) -> bool:
    """Has the editor said which character a letter is?"""
    return bool(said.get("right") or said.get("gone") or said.get("codepoints"))


def _letters_asked(a: dict, b: dict, have: dict) -> list[dict]:
    """A row for each letter not ruled, two readers agreeing or not."""
    out = []
    for i, j in pairs("alphabet", a["entries"], b["entries"]):
        item = str(i + 1) if i is not None else f"+{j + 1}"
        if not ruled(have.get(item, {})):
            first, second = (_norm(d["entries"][k]["codepoints"]) if k is not None else ""
                             for d, k in ((a, i), (b, j)))
            out.append({"list": "alphabet", "item": item, "field": "codepoints",
                        "first": first, "second": second, "why": "a letter to rule"})
    return out


def asked(name: str, root: Path = Path(".")) -> list[dict]:
    """What is still the editor's to say: `{list, item, field, first, second, why}`."""
    a, b = _sound(name, root)
    have = answers(name, root)
    out = _letters_asked(a, b, have) if name == "alphabet" else []
    for row in differ(name, a, b):
        said = have.get(row["item"], {})
        if name == "alphabet" and row["field"] in ("printed", "codepoints", "entry"):
            continue                                            # a letter's own row asks it
        # A letter ruled right is that, and no word on what the key says of it.
        right = said.get("right") and (name != "alphabet" or row["item"] == "says")
        if not (right or said.get("gone") or row["field"] in said):
            out.append({"list": name, **row, "why": "two readings"})
    if (a["notes"] or b["notes"]) and not have.get("notes"):
        out.append({"list": name, "item": "notes", "field": "", "first": " / ".join(a["notes"]),
                    "second": " / ".join(b["notes"]), "why": "a reader's note"})
    return out


def _value(field: str, said: str):
    """An answer as the field holds it."""
    if field == "level":
        return int(said)
    if field == "cited_as":
        return [x.strip() for x in said.split("; ") if x.strip()]
    if field == "codepoints":
        codes = [x.strip().upper() for x in re.split(r"\+(?=\s*[Uu]\+)", said)]
        if not all(_CODE.fullmatch(c) for c in codes):
            raise ValueError(f"{said!r} is no codepoint: U+0072, or U+0072+U+0323")
        return codes
    return said or None


def answer(name: str, item: str, root: Path = Path("."), field: str | None = None,
           value: str | None = None, second: bool = False, gone: bool = False,
           commit: bool = False) -> dict:
    """The editor's word on one thing. With a value, the field is that; with `second`, what
    the second reader has; with neither the first is right, or, for an entry only the second
    has, it belongs in the list; `gone`, there is no such entry."""
    a, b = _sound(name, root)
    have = answers(name, root)
    if item == "notes":
        said: dict = {"right": True}
    else:
        extra = item.startswith("+")
        doc = b if extra else a
        if item == "says" and name == "alphabet":
            entry, other = {"text": a["says"]}, {"text": b["says"]}
        else:
            i = int(item[1:] if extra else item) if item.lstrip("+").isdecimal() else 0
            alone = {f"+{j + 1}" for m, j in pairs(name, a["entries"], b["entries"]) if m is None}
            if not 0 < i <= len(doc["entries"]) or (extra and item not in alone):
                raise ValueError(f"{name} has no entry {item}: `harness apparatus doubts` "
                                 "names them")
            entry = doc["entries"][i - 1]
            other = {} if extra else next(
                (b["entries"][j] for m, j in pairs(name, a["entries"], b["entries"])
                 if m == i - 1 and j is not None), {})
        if field is None and (value is not None or second):
            raise ValueError("say which field: --field")
        if field is not None and field not in (*entry, *FIELDS[name], "misprint"):
            raise ValueError(f"an entry of {name} has no `{field}`: {', '.join(FIELDS[name])}")
        # What was answered before of the entry stands, but that it is not there.
        before = {k: v for k, v in have.get(item, {}).items() if k != "gone"}
        if gone:
            said = {"gone": True}
        elif field is None:
            if name == "alphabet" and item != "says" and not entry["codepoints"]:
                raise ValueError(f"letter {item}: no character was proposed. Give it one: "
                                 "--as U+XXXX")
            said = {**before, "right": True}
        else:
            to = (other.get(field) if second else _value(field, value) if value is not None
                  else entry.get(field))
            if item == "says" and isinstance(to, str):
                to = [{"ref": a["refs"][0], "text": to}]
            said = {**before, field: to}
            if field == "codepoints":
                said["printed"] = "".join(chr(int(c[2:], 16)) for c in to or ()) or "?"
            if item != "says":
                left = {k: v for k, v in {**entry, **said}.items()
                        if k != "right" and (v is not None or k in FIELDS[name])}
                if wrong := _wrong(name, left, doc["refs"], Path(root)):
                    raise ValueError(f"entry {item}: {'; '.join(wrong)}")
    if commit:
        write_atomic(answers_path(name, root), json.dumps(
            {"of": _both(name, root), "items": {**have, item: said}},
            ensure_ascii=False, indent=1) + "\n")
    return {"list": name, "item": item, "answer": said}


def entries(name: str, root: Path = Path(".")) -> list[dict]:
    """The list as it goes in: the first reading, with what the editor has said over it."""
    a, b = _sound(name, root)
    have, out = answers(name, root), []
    for i, j in pairs(name, a["entries"], b["entries"]):
        said = have.get(str(i + 1) if i is not None else f"+{j + 1}", {})
        if said.get("gone") or (i is None and not said):
            continue
        e = {**(a["entries"][i] if i is not None else b["entries"][j]),
             **{k: v for k, v in said.items() if k != "right"}}
        out.append({k: v for k, v in e.items() if v is not None or k in FIELDS[name]})
    return out


# --- into the stores ----------------------------------------------------------

#: List: its file, the key its entries stand under, what a model's rank is said of, and the
#: run it is served as.
STORE = {
    "contents": ("toc.json", "entries", "title", "toc", "Contents"),
    "illustrations": ("loi.json", "figures", "caption", "loi", "List of Illustrations"),
    "works": ("authorities.json", "authorities", "printed", "authorities", "Authorities Quoted"),
    "alphabet": ("alphabet.json", "sorts", "gloss", "alphabet", "Alphabet"),
}
_WORD_LIKE = re.compile(r"[^\s,;:.()\[\]“”]+")


def _right(e: dict, field: str):
    """A field as the book meant it, where the entry says it is misprinted there."""
    for one in e.get("misprint", "").split("; "):
        printed, _, right = one.partition(" => ")
        if right and printed == e[field]:
            return right
    return e[field]


def _folio(v):
    k = folios.key(v)
    return k if k is None or isinstance(k, int) else folios.shown(k)


def _toc(es: list[dict], root: Path) -> dict:
    from .chapters import slugify
    out, above, count = [], {}, {}
    for e in _under_parts(es, root):
        lv, n = e["level"], e["number"]
        for k in [k for k in above if k >= lv]:
            del above[k]
        if lv == 0:
            ident = "front." + slugify(e["title"])
        else:
            up = above[max(above)]["id"] if above else ""
            count[up] = count.get(up, 0) + 1
            ident = f"{up}.{n or count[up]}" if up else f"sec{n or count[up]}"
        row = {"level": lv, "chapter": None, "number": n, "title": e["title"],
               "page_start": None, "id": ident, "ref": e["ref"]}
        if at := [_folio(k) for k in pages(_right(e, "page"))]:
            row["page_start"] = at[0]
            if len(at) > 1:
                row["pages"] = at
        if lv:
            above[lv] = row
            row["chapter"] = above[min(above)]["number"]
        if "misprint" in e:
            row["misprint"] = e["misprint"]
        out.append(row)
    seen: dict[str, int] = {}
    for row in out:                     # two prefaces have no number to tell them apart by
        if row["level"] == 0:
            seen[row["id"]] = n = seen.get(row["id"], 0) + 1
            row["id"] += f"-{n}" if n > 1 else ""
    if twice := sorted({r["id"] for r in out if [x["id"] for x in out].count(r["id"]) > 1}):
        raise ValueError(f"two entries would both be {', '.join(twice)}: look at their numbers")
    return {"entries": _by_part(out, root)}


def _part_heads(rows: list[dict], root: Path) -> dict[int, dict]:
    """`{part: its heading}` where every heading of level 1 is one of the book's parts: its
    number and title are those the corpus header gives one, a `By ...` after the title
    aside. Empty where any is not."""
    from .chapters import part_titles
    titles, out = {n: _norm(t) for n, t in part_titles(root).items()}, {}
    for r in rows:
        if r["level"] != 1:
            continue
        k, said = folios.key(r["number"]), _norm(r["title"])
        t = titles.get(folios.value(k)) if k else None
        if not t or not (said == t or said.startswith(f"{t}. By ")):
            return {}
        out[folios.value(k)] = r
    return out


def _under_parts(es: list[dict], root: Path) -> list[dict]:
    """The entries with a part's own Contents, printed on a leaf of that part, under the
    part's heading in the book's. What stands outside its numbered chapters, an editor's
    note, is a chapter of that part and no front matter of the book. A book that prints
    everything in its first part's leaves is left as it is."""
    heads = _part_heads(es, root)
    first = {parse_ref(h["ref"])[0] for h in heads.values()}
    own: dict[int, list[dict]] = {}
    rest = []
    for e in es:
        p = parse_ref(e["ref"])[0]
        if p in heads and p not in first and e["level"] != 1:
            own.setdefault(p, []).append({**e, "level": e["level"] or 2})
        else:
            rest.append(e)
    at = {id(h): n for n, h in heads.items()}
    return [x for e in rest for x in (e, *own.get(at.get(id(e), 0), ()))]


def _by_part(rows: list[dict], root: Path) -> list[dict]:
    """The rows with the headings that are the book's parts taken out: a chapter is level 1
    in every book, and says its `part`. Where any heading of level 1 is not a part's, all
    of it stays. A part the Contents gives no chapters is one chapter itself."""
    heads = _part_heads(rows, root)
    if not heads:
        return rows
    part = {h["id"]: n for n, h in heads.items()}
    out, at, chapter = [], None, None
    for r, after in zip(rows, [*rows[1:], None], strict=True):
        if r["level"] == 1:
            at = part[r["id"]]
            if after is None or after["level"] < 2:
                out.append({**r, "number": None, "chapter": None, "part": at})
        elif r["level"] == 0:
            out.append(r)
        else:
            chapter = r["number"] if r["level"] == 2 else chapter
            out.append({**r, "level": r["level"] - 1, "chapter": chapter, "part": at})
    return out


def _loi(es: list[dict], root: Path) -> dict:
    from .keying import rules
    marks = set(rules(root).inventory)
    out: dict = {"figures": [], "plates": []}
    for e in es:
        native = [w for w in _WORD_LIKE.findall(e["caption"])
                  if marks & set(unicodedata.normalize("NFD", w))]
        row = {"kind": e["kind"]}
        if e["kind"] == "figure":
            row |= {"numbers": numbers(e["number"]), "caption": e["caption"],
                    "folio": _folio(_right(e, "page")), "ref": e["ref"]}
        else:
            row |= {"number": e["number"], "caption": e["caption"],
                    "opposite_folio": _folio(_right(e, "page")), "ref": e["ref"],
                    "segments": [x.strip() for x in e["caption"].split(";")]}
        row |= {"tier1": bool(native), "tier1_spans": native}
        if "misprint" in e:
            row["misprint"] = e["misprint"]
        out["plates" if e["kind"] == "plate" else "figures"].append(row)
    return out


def _cited(said: str) -> dict:
    m = re.fullmatch(r"(.+?),\s*([IVXLC]+)", said)
    return {"name": m[1] if m else said, "volume": m[2] if m else None, "short_title": None}


def _works(es: list[dict], root: Path) -> dict:
    from .chapters import slugify
    def base(e):
        name = slugify((e["author"] or e["title"] or "anon").split()[-1]).replace("-", "")
        return name + "".join(re.findall(r"\d{4}", e["year"] or "")[:1])
    bases, seen, out = [base(e) for e in es], {}, []
    for e, b in zip(es, bases, strict=True):
        seen[b] = seen.get(b, 0) + 1
        key = b + chr(ord("a") + seen[b] - 1) if bases.count(b) > 1 else b
        year = re.findall(r"\d{4}", e["year"] or "")
        ruled_off = _RULE.match(e["text"])
        printed = [{"ref": e["ref"], "folio": None, "lang": e["lang"], "kind": "entry",
                    "text": _RULE.sub(r"\1", e["text"])}]
        if e["translation"]:
            printed.append({"ref": e["ref"], "folio": None, "lang": "en", "kind": "translation",
                            "text": _RULE.sub(r"\1", e["translation"])})
        out.append({
            "key": key, "cited_as": [_cited(c) for c in e["cited_as"]], "author": e["author"],
            "author_printed": ("rule" if ruled_off else "named" if e["author"] else None),
            "title": e["title"],
            "title_en": None, "lang": e["lang"], "year": int(year[0]) if year else None,
            "place": e["place"], "container": None, "in": None, "ref": e["ref"], "folio": None,
            "printed": printed,
            "note": e.get("misprint"), "doi": None, "url": None})
    return {"authorities": out}


def _alphabet(es: list[dict], root: Path) -> dict:
    """What the key prints and no more. No letter has a sound value of its own here: another
    book's is not this one's, and turning a gloss into a symbol is a judgement."""
    doc = load("alphabet", root)
    says = (answers("alphabet", root).get("says") or {}).get("text") or doc["says"]
    return {
        "keys": [{"id": "key", "what": "the key the book prints", "ref": doc["refs"][0]}],
        "grids": {},
        "sorts": [{"sort": e["printed"], "codepoint": " ".join(e["codepoints"]), "ref": e["ref"],
                   "ipa": False, "glosses": [{"key": "key", "text": e["gloss"]}]} for e in es],
        "rules": [{"key": "key", "text": s["text"]} for s in says],
        "notes": []}


_MAKE = {"contents": _toc, "illustrations": _loi, "works": _works, "alphabet": _alphabet}


#: The lists of entries each store keeps.
_LISTS = {"contents": ("entries",), "illustrations": ("figures", "plates"),
          "works": ("authorities",), "alphabet": ("sorts",)}


def made_path(name: str, root: Path = Path(".")) -> Path:
    """What `accept` wrote the last time, by which what a person has done to a store since is
    known from what a reading said."""
    return Path(root) / DIR / f"{name}_made.json"


def _json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _raw(name: str, root: Path) -> dict:
    """The store as the readings and the answers make it, and nothing else."""
    _f, _key_, ranked, _kind, title = STORE[name]
    source = {"what": f"{title}, read off the leaves", "read_from": "the scans, by two readers",
              "refs": load(name, root)["refs"], "resp": {ranked: "#llm"}}
    return {"source": source, **_MAKE[name](entries(name, root), Path(root))}


def _as_entry(name: str, row: dict) -> dict:
    """A stored entry as `pairs` knows one, by its number and what it says."""
    if name == "alphabet":
        return {"printed": row.get("sort"), "gloss": next(iter(row.get("glosses") or [{}])).get("text")}
    if name == "works":
        return {"text": next(iter(row.get("printed") or [{}])).get("text")}
    number = row.get("number") or (_run(row["numbers"]) if row.get("numbers") else None)
    return {"number": number, SAYS[name]: row.get(SAYS[name])}


def _made(name: str, root: Path) -> dict:
    """The store as it would stand: `_raw`, with what a person has put into the file since it
    was last written. Refused where nobody can say whose a thing is."""
    p = Path(root) / "edition" / STORE[name][0]
    now, new = _json(p), _raw(name, root)
    if not now:
        return new
    if not (isinstance(now, dict) and (now.get("source") or {}).get("resp")):
        raise ValueError(f"{p} is the editor's, and no reading is written over it")
    made = _json(made_path(name, root)).get("store")
    if not made:
        raise ValueError(f"{p} was not made by `harness apparatus accept`, and is not written over")
    lists, wrong = _LISTS[name], []
    out, conflicts = merge(*({k: v for k, v in d.items() if k not in lists}
                             for d in (made, now, new)))
    wrong += conflicts
    for key in lists:
        was, is_, to = (d.get(key) or [] for d in (made, now, new))
        if len(was) != len(is_):
            raise ValueError(f"{p}: entries were put in or taken out of `{key}` by hand. Say it "
                             f"with `harness apparatus answer {name}`, which keeps it, and put "
                             "the file back")
        out[key] = list(to)
        for i, j in pairs(name, [_as_entry(name, r) for r in was], [_as_entry(name, r) for r in to]):
            if i is None or was[i] == is_[i]:
                continue
            at = _as_entry(name, was[i])
            called = _norm(at.get(SAYS[name]) or at.get("printed"))[:60]
            if j is None:
                wrong.append(f"{called!r}, which goes, and was added to by hand")
                continue
            out[key][j], bad = merge(was[i], is_[i], to[j])
            wrong += [f"{called!r}: {b}" for b in bad]
    if wrong:
        raise ValueError(f"{p} was changed by hand where the readings now say otherwise: "
                         f"{'; '.join(wrong)}. Put the one or the other right")
    return {k: out[k] for k in dict.fromkeys((*new, *out)) if k in out}    # in one order always


def _served(name: str, root: Path) -> tuple[dict | None, str]:
    """The run the list is read as, or why it has none: a run is whole leaves out of the text."""
    from .zones import load_splits
    f, _key_, _ranked, kind, title = STORE[name]
    refs = load(name, root)["refs"]
    kinds = load_splits(root)
    if text := [r for r in refs if kinds.get(r) != "apparatus"]:
        return None, f"stored and not served apart: {' '.join(text)} is no leaf of apparatus"
    ident = "authorities" if name == "works" else name
    return {"id": ident, "kind": kind, "title": title, "refs": refs,
            "source": f"edition/{f}"}, ""


def _write(p: Path, doc) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=2) + "\n")


def _notation(root: Path) -> tuple[dict, dict, dict]:
    """What the ruled letters put in force: the book's `keying.json`, its `handle.json` where a
    letter needs a key, and the notation by itself. Refused while a letter is not ruled, where
    the file says otherwise, and where the book would not load with them."""
    from . import letters
    if left := letters.waiting(root):
        raise ValueError(f"alphabet: {len(left)} letters wait for the editor: {' '.join(left)}. "
                         "`harness apparatus letters` shows them")
    rows = entries("alphabet", root)
    new = letters.notation(rows, root, letters.turned_down(root))
    p = root / "config" / "keying.json"
    was = _json(p)
    keyed, wrong = merge(_json(made_path("alphabet", root)).get("keying") or {}, was, new)
    if wrong:
        raise ValueError(f"{p} says otherwise of {', '.join(wrong)}. Put the one or the other "
                         "right: the letter's ruling, or the file")
    table = letters.keys(rows, root)
    letters.loads(root, keyed, table)
    if keyed and "_about" not in keyed:
        keyed = {"_about": "This book's own keying rules, laid over the workspace's by "
                           "harness/keying.py: the letters its key adds, as the editor ruled "
                           "them (`harness apparatus accept alphabet`).", **keyed}
    return (keyed if keyed != was else {}), table, new


def accept(name: str, root: Path = Path("."), commit: bool = False) -> dict:
    """The list into its store, a model's until the editor approves it."""
    root = Path(root)
    keyed, table, letters_ = _notation(root) if name == "alphabet" else ({}, {}, {})
    left, doc = len(asked(name, root)), _made(name, root)
    run, why = _served(name, root)
    if commit:
        # The keys first: a letter in the inventory with none stops every book's commands.
        if table:
            _write(root / "config" / "handle.json", table)
        if keyed:
            _write(root / "config" / "keying.json", keyed)
        _write(root / "edition" / STORE[name][0], doc)
        _write(made_path(name, root), {"store": _raw(name, root),
                                       **({"keying": letters_} if letters_ else {})})
        if run:
            p = root / "edition" / "runs.json"
            runs = _json(p) or {
                "_about": "Spans of leaves the edition serves as one document. The shape is "
                          "jesup/bogoras-chukchee/edition/runs.json's `_shape`."}
            had = runs.setdefault("runs", [])
            old = next((r for r in had if r["id"] == run["id"]), None)
            if old is None:
                had.append(run)
            else:                       # its title and its place in the listing are the editor's
                old |= {k: run[k] for k in ("kind", "refs", "source")}
            _write(p, runs)
    n = len(entries(name, root))
    return {"list": name, "entries": n, "asked": left, "run": run["id"] if run else why}


def approve(name: str, root: Path = Path("."), commit: bool = False) -> dict:
    """The editor's yes to the whole list: it stops being a model's."""
    root = Path(root)
    if left := asked(name, root):
        raise ValueError(f"{name}: {len(left)} still asked. `harness apparatus doubts` lists them")
    p = root / "edition" / STORE[name][0]
    now = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if {k: v for k, v in _made(name, root).items() if k != "source"} != {
            k: v for k, v in now.items() if k != "source"}:
        raise ValueError(f"{name}: what is stored is not what the readings and the answers now "
                         f"make. `harness apparatus accept {name} --commit` first")
    del now["source"]["resp"]
    if commit:
        _write(p, now)
    return {"list": name, "entries": len(entries(name, root)), "approved": True}
