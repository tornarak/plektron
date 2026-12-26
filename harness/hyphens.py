"""What the project's books print of the parts of a word broken at a line end.

`text.Book` leaves a word `open` where neither the book nor a dictionary settles its
hyphen, and the editor rules it (`rulings/hyphens.md`). The evidence is how the books print
its two halves elsewhere: `жено-` is always joined on (`женоподобный`), so `жено-отнятый`
closes; `Аре-` always takes a hyphen, so `Аре-нуквать` keeps it. This gathers that and
decides nothing.

Only words no line end cut are counted (`Book.census`), so no break is evidence for
another.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path

from . import counterpart, russian
from .detectors import EDGE_PUNCT
from .layout import PROJECT_JSON, workspace_root
from .text import Book, book

#: Marks a comparison drops: two spellings of a name differ in their stress.
_STRESS = str.maketrans("", "", "\u0300\u0301\u02ca")
#: A half shorter than this begins or ends half the vocabulary, and says nothing.
MIN_PART = 3
SHOWN = 6


def bare(token: str) -> str:
    """A word as two are compared here: NFC, edge-stripped, lower case, no stress."""
    t = unicodedata.normalize("NFD", token).strip(EDGE_PUNCT).lower().translate(_STRESS)
    return unicodedata.normalize("NFC", t)


def _stem(part: str) -> str:
    """The second half without its case ending, where enough is left to compare."""
    for e in (*russian._ENDINGS, "’s", "s"):
        e = unicodedata.normalize("NFC", e)
        if part.endswith(e) and len(part) - len(e) >= MIN_PART:
            return part[:-len(e)]
    return part


def _show(found: Counter) -> str:
    rows = sorted(found.items(), key=lambda kv: (-kv[1], kv[0]))
    more = f" +{len(rows) - SHOWN} more" if len(rows) > SHOWN else ""
    return " ".join(w if n == 1 else f"{w}×{n}" for w, n in rows[:SHOWN]) + more


def printed(root: Path) -> Counter:
    """`{word: how often}` over every checked text of the workspace."""
    ws = workspace_root(root)
    roots = [p.parent for p in sorted(ws.glob(f"*/{PROJECT_JSON}"))] if ws else [root]
    out: Counter = Counter()
    for r in roots:
        for form, (n, _) in book(r).census.items():
            out[bare(form)] += n
    return out


def parts(first: str, last: str, words: Counter) -> dict[str, str]:
    """How `words` print the two halves of a break: `first` opening a word and `last`
    ending one, each joined on and hyphenated."""
    first, last = bare(first).rsplit("-", 1)[-1], bare(last).split("-", 1)[0]
    out = {k: Counter() for k in ("whole", "first_joined", "first_hyphen",
                                  "last_joined", "last_hyphen")}
    ends = re.compile(re.escape(_stem(last)) + r"[^\W\d_]{0,3}$")
    for w, n in words.items():
        if w in (first + last, f"{first}-{last}"):
            out["whole"][w] = n
            continue
        if len(first) >= MIN_PART and w.startswith(first) and w != first:
            out["first_hyphen" if w[len(first)] == "-" else "first_joined"][w] = n
        if len(last) >= MIN_PART and (m := ends.search(w)) and m.start():
            out["last_hyphen" if w[m.start() - 1] == "-" else "last_joined"][w] = n
    return {k: _show(v) for k, v in out.items()}


def breaks(b: Book, refs: list[str]) -> Iterator[tuple[str, dict, dict]]:
    """`(ref, block, word)` for each word whose hyphen nothing has settled."""
    for ref in refs:
        for block in b.page(ref)["blocks"]:
            for w in block["words"]:
                if w.get("join") in ("open", "tier1"):
                    yield ref, block, w


def unsettled(root: Path, refs: list[str], tick: Callable | None = None) -> list[dict]:
    """A row per word the editor has yet to rule, with what the books print of it."""
    b = book(root)
    found = [x for i, ref in enumerate(refs, 1)
             for x in ([*breaks(b, [ref])], tick and tick(ref, i, len(refs)))[0]]
    words = printed(root) if found else Counter()
    table = counterpart.table(root) if found else None
    index = counterpart.other_index(root, table) if table else None

    def other(whole: str) -> str:
        """The word as the workspace's other notation prints it (`counterpart.json`)."""
        if not table:
            return ""
        hits = counterpart.match(whole, root, table, index)["matches"]
        return " ".join(f"{m['form']} ({m['refs']})" for m in hits[:2])

    rows = []
    for ref, block, w in found:
        pieces = [p[2] for p in w["at"]]
        i = next(k for k, x in enumerate(block["words"]) if x is w)
        near = block["words"][max(0, i - 4):i + 5]
        for k, (left, right) in enumerate(zip(pieces, pieces[1:], strict=False)):
            if not left.rstrip().endswith("-"):
                continue
            word = w["text"].strip(EDGE_PUNCT)
            rows.append({"ref": ref, "word": word, "line": w["at"][k][0],
                         "native": w["join"] == "tier1",
                         **parts(left.rstrip().rstrip("-"), right, words),
                         "other_book": other(word.replace("-", "")),
                         "context": " ".join(x["text"] for x in near)})
    return rows
