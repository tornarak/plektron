"""The alphabet key, as a chart: `edition/alphabet.json` joined to what this
edition has since worked out about it.

    edition/alphabet.json   the two printed keys transcribed (scan 1-030 is the
                         p. 10 key), and Mythology's own arrangement of the
                         sorts into grids
    ipa.RULES            what each sort is worth, on Bogoras's own account,
                         with its grade and its hedge
    ipa.MODERN           what a current description calls the same sound
    lookup.index         how often the sort actually occurs in the keyed corpus

**This module only joins them.** It settles nothing: where the four disagree the chart
shows all four, and a sort that is no sound of Chukchi today says what it is.

**The store and `keying_spec.md` state the codepoints twice, on purpose.** The spec owns
the inventory and the store has to be machine-readable; `check` compares them and fails on
a divergence.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .layout import repo_root

STORE = "edition/alphabet.json"
SPEC = "keying_spec.md"


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def load(root: Path = Path(".")) -> dict:
    """The store, or an empty one. A store, so absence is emptiness."""
    p = Path(root) / STORE
    if not p.exists():
        return {"keys": [], "grids": {}, "sorts": [], "rules": [], "notes": []}
    return json.loads(p.read_text(encoding="utf-8"))


def _attestations(root: Path) -> dict[str, int]:
    """How many attested forms carry each sort, by longest match.

    Counted over forms rather than occurrences, and over the *keyed* corpus only: a sort
    with no count is not thereby absent from the book. The key `""` holds the number of
    forms.
    """
    from . import lookup
    from .marks import MarksConfigError

    # Only a missing config is absorbed. A corpus that will not read must raise, or the
    # chart would show confident zeros.
    try:
        idx = lookup.index(Path(root))
    except MarksConfigError:
        return {}
    forms = {d["form"] for v in idx.get("buckets", {}).values()
             for d in v.get("forms", {}).values()}
    return {"": len(forms)} | _count(forms)


def _count(forms: set[str]) -> dict[str, int]:
    from . import ipa

    seqs = sorted((_nfd(s) for s, _, _, _ in ipa.RULES), key=len, reverse=True)
    out: dict[str, int] = {}
    for f in forms:
        w = _nfd(f).lower()
        seen = set()
        i = 0
        while i < len(w):
            for s in seqs:
                if w.startswith(s, i):
                    seen.add(s)
                    i += len(s)
                    break
            else:
                i += 1
        for s in seen:
            out[s] = out.get(s, 0) + 1
    return out


def chart(root: Path = Path(".")) -> dict:
    """The whole page's data: the grids, and one record per sort.

    `ipa` is Bogoras's own account, `modern` a current description's, and `hedge` the
    second value where a source offered two and this edition emits the first. A sort the
    rule table has no value for comes back with `ipa: ""` and `why` saying so.
    """
    from . import ipa as I

    store = load(root)
    rules = {_nfd(s): (out, grade, alt) for s, out, grade, alt in I.RULES}
    modern = {_nfd(k): v for k, v in I.MODERN.items()}
    signs = {_nfd(k): v for k, v in I.SIGNS.items()}
    absent = {_nfd(k): v for k, v in I.NOT_TODAY.items()}
    counts = _attestations(Path(root))

    rows = []
    for i, s in enumerate(store.get("sorts", []), 1):
        key = _nfd(s["sort"])
        # A book whose own key gives a letter another sound says so by `ipa: false`.
        out, grade, alt = rules.get(key, ("", "", "")) if s.get("ipa") else ("", "", "")
        if not out:
            out = signs.get(key, "")
        phoneme, note = modern.get(key, ("", ""))
        rows.append({
            "sort": s["sort"],
            # Positional and not the sort itself: `ʟ̣` and `ʟ` would differ by a
            # combining mark in a URL somebody has to be able to paste.
            "anchor": f"sort-{i}",
            "codepoint": s.get("codepoint", ""),
            "glosses": s.get("glosses", []),
            "note": s.get("note", ""),
            "ipa": out if any(map(str.isalpha, out)) or key in signs else "",
            "grade": grade,
            "hedge": alt,
            "modern": phoneme,
            "modern_note": note,
            "today": "" if phoneme else absent.get(key, ""),
            "forms": counts.get(key, 0),
            # Said rather than left to be inferred from an empty `ipa`, which could mean
            # "not yet worked out".
            "why": "" if out and out != "-" else "no sound",
        })
    return {
        "keys": store.get("keys", []),
        "grids": store.get("grids", {}),
        "rules": store.get("rules", []),
        "notes": store.get("notes", []),
        "sorts": rows,
        "by_sort": {r["sort"]: r for r in rows},
        "attested_forms": counts.get("", 0),
    }


#: The `keying_spec.md` sections whose tables are keyed by the sort itself.
#: **Never §2.1**, whose rows are keyed by a description of the mark, so there is nothing
#: to join on. **Never §3**, whose table looks identical and means the opposite: a
#: forbidden lookalike beside the codepoint that should have been keyed.
SPEC_SECTIONS = ("### 2.2 ", "### 2.3 ")

#: The header a codepoint column carries in each: §2.2 calls it NFD because its
#: sorts are sequences, §2.3 Codepoint because its are atomic.
_CODE_HEADERS = ("nfd", "codepoint")
_SORT_HEADERS = ("sort", "glyph")


def _cells(line: str) -> list[str]:
    return [_clean(c) for c in line.strip().strip("|").split("|")]


def spec_codepoints(root: Path = Path(".")) -> dict[str, str]:
    """`{sort: codepoint}` as `keying_spec.md` §2.2-2.3 tabulate them.

    Columns are found by their header names, never by the shape of a cell, so a table that
    means something else is not mistaken for this one.
    """
    p = repo_root() / SPEC
    if not p.exists():
        return {}
    text = p.read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for head in SPEC_SECTIONS:
        start = text.find(head)
        if start < 0:
            continue
        nxt = text.find("\n### ", start + 1)
        body = text[start:nxt if nxt > 0 else len(text)]
        cols: tuple[int, int] | None = None
        for line in body.splitlines():
            if not line.startswith("|"):
                cols = None
                continue
            cells = _cells(line)
            if cols is None:
                lower = [c.lower() for c in cells]
                si = next((i for i, c in enumerate(lower)
                           if c in _SORT_HEADERS), None)
                ci = next((i for i, c in enumerate(lower)
                           if c in _CODE_HEADERS), None)
                if si is not None and ci is not None:
                    cols = (si, ci)
                continue
            if set("".join(cells)) <= set("-: "):        # the separator row
                continue
            si, ci = cols
            if max(si, ci) < len(cells) and cells[si] and cells[ci]:
                out[_nfd(cells[si])] = cells[ci]
    return out


def _clean(s: str) -> str:
    """Markdown emphasis, code ticks and the dotted circle off; space folded."""
    s = s.replace("**", "").replace("*", "").replace("`", "").replace("◌", "")
    return " ".join(s.split())


def check(root: Path = Path(".")) -> dict:
    """The gate: the store against `ipa.RULES` and against `keying_spec.md`.

    What fails: a sort's `ipa` flag that disagrees with whether the rule table has a row; a
    row whose sort the store does not list; a grid cell naming a sort the store does not
    list; and a codepoint the spec and the store disagree on.
    """
    from . import ipa as I

    store = load(root)
    errors: list[dict] = []
    sorts = {_nfd(s["sort"]): s for s in store.get("sorts", [])}
    rules = {_nfd(s) for s, _, _, _ in I.RULES}

    for key, s in sorts.items():
        if bool(s.get("ipa")) != (key in rules):
            errors.append({
                "sort": s["sort"], "rule": "ipa-flag-stale",
                "detail": f"store says ipa={bool(s.get('ipa'))}, "
                          f"ipa.RULES {'has' if key in rules else 'has no'} row"})
    for key in sorted(rules - set(sorts)):
        errors.append({"sort": key, "rule": "sort-missing",
                       "detail": "ipa.RULES has a row and the store no entry"})

    for name, grid in (store.get("grids") or {}).items():
        for row in grid.get("rows", []):
            for cell in row.get("cells", []):
                if cell and _nfd(cell) not in sorts:
                    errors.append({"sort": cell, "rule": "grid-cell-unknown",
                                   "detail": f"in the {name} grid"})

    spec = spec_codepoints(root)
    checked = 0
    for key, s in sorts.items():
        want = spec.get(key)
        if want is None:
            continue
        checked += 1
        if _norm_code(want) != _norm_code(s.get("codepoint", "")):
            errors.append({
                "sort": s["sort"], "rule": "codepoint-disagreement",
                "detail": f"keying_spec.md says {want!r}, "
                          f"the store says {s.get('codepoint', '')!r}"})

    return {"sorts": len(sorts), "spec_checked": checked, "errors": errors}


def _norm_code(s: str) -> str:
    """`a + U+0308` and `a+U+0308` are one codepoint spelling."""
    return re.sub(r"\s+", "", s).upper()
