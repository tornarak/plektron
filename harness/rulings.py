"""The editor's rulings over the generator — what a collator used to answer on
every page, answered once, in a text's `config/`.

**A ruling is about the thing it judges, not about a page**, and that is what
lets it outlive regeneration. A collator editing a copy of the generated page
left that copy `drifted` by every later change upstream, its answers to be
carried across by hand; a ruling here is read on every run, so a regenerated
page carries it by construction (`docs/open-questions.md`, "Collation could
write rulings rather than pages").

Each kind is one markdown table, keyed by what it judges:

- `hyphens.md` — `| token | ruling | note |`, ruling `close` or `keep`. A
  line-end hyphen the corpus cannot decide: it sets neither spelling away from a
  line end, or both. The scan cannot decide it either, the hyphen standing at the
  line end by definition, so the ruling is about the *word*, matched without
  regard to case, and holds wherever the word breaks.
- `notes.md` — `| ref | line | ruling | note |`, ruling `continues`. Foot-text
  running over from the previous page, keyed by its first line's ALTO `@ID`,
  which `gt/ocr/` never renumbers.

**An anchor that no longer resolves applies to nothing**, and the question it
answered comes back: a note ruling whose line no longer heads a markerless note
is simply not consulted, so the page asks again. A ruling cannot go stale in
front of a reader; it can only stop applying.

Malformed tables raise rather than skip a row, because a ruling silently dropped
reads exactly like a question nobody answered.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

HYPHENS = "hyphens.md"
NOTES = "notes.md"
HYPHEN_RULINGS = ("close", "keep")
NOTE_RULINGS = ("continues",)


class Malformed(ValueError):
    """A ruling table the loader will not guess about."""


def _rows(path: Path, width: int) -> list[tuple[int, list[str]]]:
    """A markdown table's body rows as `(line number, cells)`; none if absent."""
    if not path.exists():
        return []
    out, seen_rule = [], False
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not seen_rule:
            seen_rule = set(s) <= set("|-: ")
            continue                                  # the header, then the rule
        if len(cells) != width:
            raise Malformed(f"{path.name}:{no}: {len(cells)} cells, expected {width}")
        out.append((no, [unicodedata.normalize("NFD", c) for c in cells]))
    return out


def hyphens(root: Path = Path(".")) -> dict[str, bool]:
    """`{casefolded token: close?}` from `config/hyphens.md`."""
    path = Path(root) / "config" / HYPHENS
    out: dict[str, bool] = {}
    for no, (token, ruling, _note) in _rows(path, 3):
        if "-" not in token or ruling not in HYPHEN_RULINGS:
            raise Malformed(f"{path.name}:{no}: {token!r} {ruling!r} — a hyphenated "
                            f"token and one of {', '.join(HYPHEN_RULINGS)}")
        key = token.lower()                        # as `detectors._fold` keys it
        if key in out:
            raise Malformed(f"{path.name}:{no}: {token!r} is ruled twice")
        out[key] = ruling == "close"
    return out


def note_runovers(root: Path = Path(".")) -> set[tuple[str, str]]:
    """`{(ref, line @ID)}` for every note ruled foot-text running over from the
    previous page, from `config/notes.md`. Both halves are matched, so a ruling
    reaches only the page it names, whatever shape that page's ids have."""
    path = Path(root) / "config" / NOTES
    out: set[tuple[str, str]] = set()
    for no, (ref, line, ruling, _note) in _rows(path, 4):
        if not ref or not line or ruling not in NOTE_RULINGS:
            raise Malformed(f"{path.name}:{no}: needs ref, line and one of "
                            f"{', '.join(NOTE_RULINGS)}")
        out.add((ref, line))
    return out
