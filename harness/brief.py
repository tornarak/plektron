"""What a reader of one book is told, and the places on one page it is asked to look at.

`page-reader`'s contract is every book's. The rest is here, from the book's own files, so that
a Claude reader (`reading brief`) and one of another program (its system prompt) are told the
same by one builder. The letters are made from the tables that check them (`keying.json`,
`handle.json`) and never written out by hand: prose about them went on calling a letter of a
second book an error after the tables had been put right.
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from .keying import rules
from .layout import native_langs, repo_root, workspace_root

BOOK = Path("config/reading.md")
PLACES = Path("config/places.json")

#: The commands a page reader is given the use of, in the order it meets them.
COMMANDS = ("lines gaps", "lines list", "lines numbered", "reading sheets", "reading zoom",
            "reading lookup", "reading set", "reading codepoints", "reading check",
            "corpus normalize")


class BriefError(ValueError):
    """A brief that cannot be made whole, and must not be sent in part."""


def _code(s: str) -> str:
    return "+".join(c if c.isascii() and c.isalpha() else f"U+{ord(c):04X}" for c in s)


def letters(root: Path) -> str:
    """The book's special letters and marks, each with its codepoint and its key; what may
    never stand for one; and what the book's own key says of the letters it adds."""
    from .marks import handle_table
    r, keys = rules(root), handle_table(root).tokens
    out = ["| letter or mark | codepoint | name | key |", "|---|---|---|---|"]
    for c in sorted(r.inventory, key=lambda c: (bool(unicodedata.combining(c)), c)):
        shown = f"◌{c}" if unicodedata.combining(c) else c
        out.append(f"| `{shown}` | U+{ord(c):04X} | {unicodedata.name(c).lower()} "
                   f"| `{keys.get(c, '')}` |")
    out.append("\nA mark that combines is typed after its letter. No other special letter is keyed.")
    for mark, bases in sorted(r.mark_license.items()):
        latin = sorted(b for b in bases if unicodedata.name(b).startswith("LATIN"))
        out.append(f"`◌{mark}` sits on {', '.join(f'`{b}`' for b in latin)} and no other letter.")
    traps: dict[str, list[str]] = {}
    for bad, good in r.tier1_traps.items():
        traps.setdefault(good, []).append(f"`{bad}` U+{ord(bad):04X}")
    out.append("\n**Never typed in a native word**: " + "; ".join(
        f"{', '.join(b)} for `{g}`" for g, b in sorted(traps.items())) + ".")
    own = root / "edition/alphabet.json"
    if own.exists():
        said = [(s["sort"], s["glosses"][0]["text"]) for s in
                json.loads(own.read_text(encoding="utf-8"))["sorts"] if s.get("glosses")]
        if said:
            out.append("\n**What the book's own key says**: " + "; ".join(
                f"`{unicodedata.normalize('NFD', a)}` {b}" for a, b in said) + ".")
    return "\n".join(out)


@lru_cache(maxsize=4)
def _alphabet(path: str, _mtime: int) -> frozenset[str]:
    from safetensors import safe_open
    with safe_open(path, "pt") as f:
        meta = json.loads((f.metadata() or {}).get("kraken_meta", "{}"))
    return frozenset("".join(k for m in meta.values() if isinstance(m, dict)
                             for k in m.get("codec", {})))


def unwritable(model: Path, root: Path) -> list[str] | None:
    """The book's letters the recognizer at `model` has no way to write, or None where its
    alphabet cannot be read off its file."""
    if model.suffix != ".safetensors" or not model.exists():
        return None
    known = _alphabet(str(model), model.stat().st_mtime_ns)
    return sorted(c for c in rules(root).inventory if c not in known) if known else None


_MODEL = re.compile(r"label: recognition;[^<]*?\bmodel: ([^;<]+)")


def draft(root: Path) -> str:
    """Which recognizer made the drafts, off their own record, and what it cannot write."""
    made: dict[str, int] = {}
    for p in sorted((root / "mz/ocr").glob("*.xml")):
        for m in _MODEL.findall(p.read_text(encoding="utf-8")):
            made[m.strip()] = made.get(m.strip(), 0) + 1
    if not made:
        raise BriefError("no page of mz/ocr/ says which recognizer made it: `lines predict` first")
    out = []
    for name in sorted(made):
        at = next((b / name for b in (root, workspace_root(root)) if b and (b / name).exists()),
                  Path(name))
        lacks = unwritable(at, root)
        out.append(f"`{Path(name).name}`: " + (
            "its alphabet cannot be read off its file, so take it to write none of the "
            "letters above" if lacks is None else
            "it cannot write " + ", ".join(f"`{'◌' if unicodedata.combining(c) else ''}{c}`"
                                           for c in lacks) if lacks else
            "it can write every letter above, and still mistakes one for another"))
    return "The drafts were made by " + "; ".join(out) + "."


def commands(root: Path) -> str:
    """The use of each command, cut from its entry in `VERBS.md`: what it does, its flags."""
    doc = (repo_root() / "harness/VERBS.md").read_text(encoding="utf-8")
    out = []
    for name in COMMANDS:
        entry = re.search(rf"^### {name}\b.*?(?=^### |^---$|\Z)", doc, re.M | re.S)
        does = entry and re.search(r"^\*\*Does\*\* (.*)$", entry[0], re.M)
        if not does:
            raise BriefError(f"VERBS.md has no entry that says what `{name}` does")
        flags = re.search(r"^```\n(.*?)^```", entry[0], re.M | re.S)
        out.append(entry[0].split("\n", 1)[0] + "\n" + does[1]
                   + (f"\n```\n{flags[1]}```" if flags else ""))
    return "\n\n".join(out)


def brief(root: Path = Path(".")) -> str:
    """Everything true of the book at `root` that a reader of any of its pages is told."""
    root = Path(root).resolve()
    own = root / BOOK
    if not own.exists():
        raise BriefError(f"{own} does not exist: what a reader of this book must know goes there")
    return "\n\n".join([
        "# The brief of this book",
        f"Its folder: `{root}`. Every `harness` command ends with `--root {root}`, and every "
        "store path is relative to it.",
        "Its native languages, by code: " + ", ".join(sorted(native_langs(root))) + ".",
        own.read_text(encoding="utf-8").strip(),
        "## Its letters", letters(root),
        "## Its drafts", draft(root),
        "## The commands", "This is their whole use; `verbs show` has nothing to add.",
        commands(root),
    ]) + "\n"


# --- the places to look at --------------------------------------------------------

def _tokens(text: str) -> list[str]:
    return [w for t in text.split()
            if (w := t.strip("“”‘’\"(),.;:!?[]—¹²³⁴⁵⁶⁷⁸⁹")) and any(c.isalpha() for c in w)]


def native_lines(texts: dict[int, str], root: Path) -> dict[int, list[str]]:
    """The words of each line that may be native, by the draft: every word of a line where a
    third carry the notation, and elsewhere those that do."""
    from .detectors import bears_inventory
    r = rules(root)
    out = {}
    for i, text in texts.items():
        words = _tokens(unicodedata.normalize("NFD", text))
        marked = [w for w in words if bears_inventory(w, r)]
        if marked:
            out[i] = words if 3 * len(marked) >= len(words) else marked
    return out


def places(texts: dict[int, str], root: Path = Path(".")) -> list[dict]:
    """`{ask, lines}`: where a page's draft has something its recognizer is known to get
    wrong, from the book's `config/places.json`. The words are the draft's, and each question
    names every letter it may be: an answer in the list would be two readers' answer."""
    path = Path(root) / PLACES
    if not path.exists():
        return []
    native = native_lines(texts, root)
    out = []
    for q in json.loads(path.read_text(encoding="utf-8"))["places"]:
        find = re.compile(unicodedata.normalize("NFD", q["find"]))
        hits = {i: got for i, ws in native.items()
                if (got := list(dict.fromkeys(w for w in ws if find.search(w))))}
        if hits:
            out.append({"ask": q["ask"], "lines": hits})
    return out


def undrafted(texts: dict[int, str]) -> list[int]:
    """The lines the machine read nothing for: one a zone review split or added. Nothing in a
    draft can point at a place on them, and a page of them would look like a page of none."""
    return [i for i, text in texts.items() if not text.strip()]


def places_text(texts: dict[int, str], root: Path = Path(".")) -> str:
    bare = undrafted(texts)
    rows = [f"- No machine has read line{'s' * (len(bare) > 1)} {', '.join(map(str, bare))}: "
            "read every letter."] if bare else []
    rows += [f"- {p['ask']}\n" + "\n".join(f"  - line {i}: " + ", ".join(ws)
                                         for i, ws in p["lines"].items())
            for p in places(texts, root)]
    return "\n".join(rows) or "- none listed: read as you find it."
