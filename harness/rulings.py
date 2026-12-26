"""The editor's rulings over the generator — each question a page raises that no
rule can decide, answered once, in a text's `rulings/`.

**`rulings/` is not `config/`.** `config/` tunes a pass; a ruling is a judgement
about the book, keyed by what it judges, at the rank of whoever made it, and the
generator joins it into every page. Not `gt/` either, which holds the artifact
reproduced and human-checked: a ruling may be a model's proposal.

**A ruling is about the thing it judges, not about a page**, and that is what
lets it outlive regeneration: a ruling here is read on every run, so a
regenerated page carries it by construction (`docs/decisions.md`, "The TEI is a
join, and collation is not a pass").

Each kind is one markdown table, keyed by what it judges:

- `hyphens.md` — `| token | ruling | note |`, ruling `close` or `keep`. A
  line-end hyphen the corpus cannot decide: it sets neither spelling away from a
  line end, or both. The scan cannot decide it either, the hyphen standing at the
  line end by definition, so the ruling is about the *word*, matched without
  regard to case, and holds wherever the word breaks. Ruling `join` is the
  other case: a word broken at a line end with no hyphen printed, which only a
  human can see is one word; the row spells it whole.
- `notes.md` — `| ref | line | ruling | note |`, ruling `continues`. Foot-text
  running over from the previous page, keyed by its first line's ALTO `@ID`,
  which `gt/ocr/` never renumbers.
- `blocks.md` — `| ref | first | last | kind | status | by | seen | note |`, kind
  `p`, `quote`, `paraphrase`, `title`, `heading` or `attribution`. What a
  `MainZone-Other` band is, keyed by its first and last line `@ID`. **It
  carries a rank, as the language tables do**: `status` says proposed or
  ratified and the page writes `#llm` or `#gt`, `by` names who proposed it, and
  `seen` hashes what the band held when it was ruled, so a band edited since is
  listed for a second look (`band_seen`).

**An anchor that no longer resolves applies to nothing**, and the question it
answered comes back: a note ruling whose line no longer heads a markerless note
is simply not consulted, so the page asks again. A ruling cannot go stale in
front of a reader; it can only stop applying.

Malformed tables raise rather than skip a row, because a ruling silently dropped
reads exactly like a question nobody answered.

**Languages are the one kind that is not the text's**, and so live in the
workspace's `rulings/languages/`, read through `layout.shared` like any store a
text shares: the same form in another of the author's books is the same word.
`forms.md` rules a form wherever it stands —
`| form | lang | by | word | gloss | gloss-note | note |`, the middle three
optional (below); a form of several words is a phrase (`phrases`) — and
`overrides.md` rules one occurrence,
`| page | line | form | lang | by | note |`, the page book-qualified
(`chukchi-1-044`) because the store is shared. `by` is whose ruling it is,
`llm` or `ed`, and the rank the TEI carries follows it. No row-by-row review is
coming: a model's row stands at `#llm`, and the editor rules only the forms a
reader finds wrong (`docs/decisions.md`, "A model's language ruling stands").
`lang` is one of:

- a `langs.py` code — the form is a word of that language;
- **several codes, space-separated** (`ckt kpy`) — the book gives it as a word of
  each, as it does `taˊn˙ñɪtan`, which "both tribes call each other". TEI's
  `xml:lang` holds one tag, so the page says `mul` and this store says which;
- **`und`** — the contexts were read and the book does not settle it. Not the same
  as no row, which means nobody has looked;
- **`mul`** — translingual: used across the region's languages and owned by none,
  as the dog-driving calls are (the editor, 2026-12-23). The page says `mul` for
  this and for several codes alike;
- **`none`** — not a foreign form at all (`Döring`), set as plain text.
"""
from __future__ import annotations

import re
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from .langs import LANGS
from .layout import shared
from .refs import norm_ref

#: A text's rulings directory, beside `gt/` and `config/`; the workspace holds one
#: too, for the language rulings.
DIR = "rulings"
HYPHENS = "hyphens.md"
NOTES = "notes.md"
HYPHEN_RULINGS = ("close", "keep")
NOTE_RULINGS = ("continues",)

LANG_DIR = f"{DIR}/languages"
LANG_FORMS = "forms.md"
LANG_OVERRIDES = "overrides.md"
#: The ruling that a detected form is not foreign: the generator sets it as text.
NOT_FOREIGN = "none"
#: BCP-47's undetermined and multiple-languages codes. `und` is written in a
#: ruling; `mul` never is — it is what the page says for a ruling of several codes.
UNDETERMINED, SEVERAL = "und", "mul"
LANG_STATUSES = ("proposed", "ratified")
#: **Who ruled a language row, as its table spells it** — the `by` column:
#: `llm`, a model's reading, standing at `#llm` with no review coming to raise
#: it; `ed`, the editor's own ruling. The tables say *whose* because that is the
#: whole of what the column records now (`docs/decisions.md`, "A model's language
#: ruling stands"); a status of `proposed` read as a queue nobody would work.
#: Read into the rank's two words, which every consumer of these stores reads.
LANG_BY = {"llm": "proposed", "ed": "ratified"}
BY_OF = {v: k for k, v in LANG_BY.items()}


def _by(cell: str) -> str:
    """A `by` cell as the rank's word; anything else stays unreadable, so the
    row is refused rather than read as `proposed`."""
    return LANG_BY.get(cell, f"by {cell!r}")
#: The rank a ruled language carries in the TEI. A proposal is a model's work
#: awaiting ratification; a ratified ruling is transcluded from this store and
#: re-derived from it by `validate` on every run.
LANG_RANK = {"proposed": "#llm", "ratified": "#gt"}


class Malformed(ValueError):
    """A ruling table the loader will not guess about."""


def _rows(path: Path, width: int) -> list[tuple[int, list[str]]]:
    """A markdown table's body rows as `(line number, cells)`; none if absent."""
    if not path.exists():
        return []
    return _table_rows(path.read_text(encoding="utf-8"), path.name, width)


def _table_rows(text: str, name: str, width: int) -> list[tuple[int, list[str]]]:
    out, seen_rule = [], False
    for no, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not seen_rule:
            seen_rule = set(s) <= set("|-: ")
            continue                                  # the header, then the rule
        if len(cells) != width:
            raise Malformed(f"{name}:{no}: {len(cells)} cells, expected {width}")
        out.append((no, [unicodedata.normalize("NFD", c) for c in cells]))
    return out


def _hyphen_table(root: Path) -> dict[str, str]:
    """`{casefolded token: ruling}`, every row of `rulings/hyphens.md`."""
    path = Path(root) / DIR / HYPHENS
    out: dict[str, str] = {}
    for no, (token, ruling, _note) in _rows(path, 3):
        if ruling not in (*HYPHEN_RULINGS, "join") or (
                ruling != "join" and "-" not in token):
            raise Malformed(f"{path.name}:{no}: {token!r} {ruling!r} — a hyphenated "
                            f"token and one of {', '.join(HYPHEN_RULINGS)}, or a "
                            f"word and join")
        key = token.lower()                        # as `detectors._fold` keys it
        if key in out:
            raise Malformed(f"{path.name}:{no}: {token!r} is ruled twice")
        out[key] = ruling
    return out


def hyphens(root: Path = Path(".")) -> dict[str, bool]:
    """`{casefolded token: close?}` from `rulings/hyphens.md`: its `close` and
    `keep` rows, a hyphen the line end holds."""
    return {k: r == "close" for k, r in _hyphen_table(root).items() if r != "join"}


def hyphen_joins(root: Path = Path(".")) -> frozenset[str]:
    """The casefolded words `rulings/hyphens.md` rules `join`: a word the print
    breaks at a line end **with no hyphen at all**, `ђоон` / `каlе́` (1-370),
    which nothing on the line can tell from two words. `detectors.joined_words`
    rejoins it as the row spells it, its own hyphen and all."""
    return frozenset(k for k, r in _hyphen_table(root).items() if r == "join")


def note_runovers(root: Path = Path(".")) -> set[tuple[str, str]]:
    """`{(ref, line @ID)}` for every note ruled foot-text running over from the
    previous page, from `rulings/notes.md`. Both halves are matched, so a ruling
    reaches only the page it names, whatever shape that page's ids have."""
    path = Path(root) / DIR / NOTES
    out: set[tuple[str, str]] = set()
    for no, (ref, line, ruling, _note) in _rows(path, 4):
        if not ref or not line or ruling not in NOTE_RULINGS:
            raise Malformed(f"{path.name}:{no}: needs ref, line and one of "
                            f"{', '.join(NOTE_RULINGS)}")
        out.add((ref, line))
    return out


SEAMS = "seams.md"
#: `continues`: an element and its unit run across; `resumes`: the element runs
#: across and the page opens a new unit of it — a list at its next item, a
#: quotation at a new paragraph; `fresh`: nothing runs across.
SEAM_RULINGS = ("continues", "resumes", "fresh")
_SEAM_HEADER = "| ref | ruling | by | note |"


def seams(root: Path = Path(".")) -> dict[str, tuple[str, str, str]]:
    """`{ref: (ruling, by, note)}` from `rulings/seams.md`, keyed by the page *after*
    the gap. A ruling settles a gap the two witnesses do not — the measured indent
    (`data/opens.json`) and the zone label — and so must say why (`note`)."""
    path = Path(root) / DIR / SEAMS
    out: dict[str, tuple[str, str, str]] = {}
    for no, (ref, ruling, by, note) in _rows(path, 4):
        where = f"{path.name}:{no}"
        try:
            ref = norm_ref(ref)
        except ValueError as e:
            raise Malformed(f"{where}: {e}") from e
        if ruling not in SEAM_RULINGS:
            raise Malformed(f"{where}: ruling {ruling!r} — one of "
                            f"{', '.join(SEAM_RULINGS)}")
        if not _BY.fullmatch(by):
            raise Malformed(f"{where}: by {by!r} — `ed`, or `model:NAME`")
        if not note:
            raise Malformed(f"{where}: a seam ruling overrides the witnesses, so it "
                            "says why")
        if ref in out:
            raise Malformed(f"{where}: {ref} is ruled twice")
        out[ref] = (ruling, by, note)
    return out


def set_seam(root: Path, ref: str, ruling: str, note: str, by: str = "ed",
             commit: bool = False) -> dict:
    """Write (or replace) the ruling on the gap before `ref` in `rulings/seams.md`.
    Report-only unless `commit`; the table is checked whole before it is written."""
    ref = norm_ref(ref)
    if ruling not in SEAM_RULINGS:
        raise Malformed(f"ruling {ruling!r} — one of {', '.join(SEAM_RULINGS)}")
    note = " ".join(note.split()).replace("|", "/")
    if not note:
        raise Malformed("a seam ruling overrides the witnesses, so it says why")
    path = Path(root) / DIR / SEAMS
    before = seams(root)
    was = before.get(ref)
    rows = {**before, ref: (ruling, by, note)}
    if commit:
        text = (path.read_text(encoding="utf-8") if path.exists() else
                "# The seams the witnesses do not settle: the editor's rulings\n\n"
                "Keyed by the page *after* the gap. `continues`: a paragraph or "
                "quotation runs across it, and the generator writes `@part` on both "
                "sides; `fresh`: it does not. A gap the measured indent and the zone "
                "label agree on needs no row. Written by `harness tei seam`.\n\n")
        head = text.split(_SEAM_HEADER)[0].rstrip("\n") + "\n\n"
        body = "\n".join(f"| {r} | {g} | {b} | {n} |" for r, (g, b, n) in sorted(rows.items()))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{head}{_SEAM_HEADER}\n|---|---|---|---|\n{body}\n",
                        encoding="utf-8")
        seams(root)
    return {"ref": ref, "ruling": ruling, "was": was[0] if was else "",
            "by": by, "note": note, "committed": commit}


#: The source's own errors, corrected. **Not a misread**: what the recognizer
#: got wrong is a `gt/ocr/` correction, and `gt/` keeps what the page prints. A
#: misprint stays printed in `<sic>`, and the correction stands beside it in
#: `<corr>` at the row's rank, so the edition never silently says what Bogoras
#: did not.
ERRATA = "errata.md"
_ERRATA_HEADER = "| ref | line | printed | corrected | status | by | note |"


@dataclass(frozen=True)
class Erratum:
    corrected: str
    status: str
    by: str
    note: str

    @property
    def rank(self) -> str:
        return LANG_RANK[self.status]


def errata(root: Path = Path(".")) -> dict[tuple[str, str, str], Erratum]:
    """`{(ref, line @ID, printed): Erratum}` from `rulings/errata.md` —
    `| ref | line | printed | corrected | status | by | note |`.

    **Keyed by the line and the printed string**, as a language override is, so
    re-cutting a band moves nothing and correcting the line in `gt/ocr/` until it
    no longer prints the string leaves the row reaching nothing, which `tei
    rulings` reports. The printed string must stand once on its line: twice, and
    the row could mean either."""
    path = Path(root) / DIR / ERRATA
    return _errata_table(path.read_text(encoding="utf-8") if path.exists() else "",
                         path.name)


def _errata_table(text: str, name: str) -> dict[tuple[str, str, str], Erratum]:
    """`errata`'s rows, parsed out of the table's text rather than its file, so a
    writer can check a table before anything is on disk."""
    out: dict[tuple[str, str, str], Erratum] = {}
    for no, (ref, line, printed, corrected, status, by, note) in _table_rows(text, name, 7):
        where = f"{name}:{no}"
        if not (ref and line and printed and corrected):
            raise Malformed(f"{where}: ref, line, printed and corrected are required")
        try:
            ref = norm_ref(ref)
        except ValueError as e:
            raise Malformed(f"{where}: {e}") from e
        if printed == corrected:
            raise Malformed(f"{where}: the correction is the printed text")
        if status not in LANG_STATUSES:
            raise Malformed(f"{where}: status {status!r} — one of "
                            f"{', '.join(LANG_STATUSES)}")
        if not _BY.fullmatch(by):
            raise Malformed(f"{where}: by {by!r} — `ed`, or `model:NAME`")
        if by == "ed" and status != "ratified":
            raise Malformed(f"{where}: a correction by `ed` is a human's act, so "
                            "ratified")
        key = (ref, line, printed)
        if key in out:
            raise Malformed(f"{where}: {printed!r} on {ref} {line} is corrected twice")
        out[key] = Erratum(corrected, status, by, note)
    return out


def set_erratum(root: Path, ref: str, line: str, printed: str, corrected: str,
                note: str = "", by: str = "ed", commit: bool = False) -> dict:
    """Write (or replace) the correction of `printed` on `line` in
    `rulings/errata.md`, as the editor's (`ed`, ratified). Report-only unless
    `commit`; the table is checked whole before it is written."""
    ref = norm_ref(ref)
    printed, corrected = (unicodedata.normalize("NFD", s.strip())
                          for s in (printed, corrected))
    if "|" in printed + corrected:
        raise Malformed("a `|` cannot stand in a table cell")
    note = unicodedata.normalize("NFD", " ".join(note.split())).replace("|", "/")
    status = "ratified" if by == "ed" else "proposed"
    path = Path(root) / DIR / ERRATA
    before = errata(root)
    key = (ref, line, printed)
    was = before.get(key)
    rows = {**before, key: Erratum(corrected, status, by, note)}
    text = (path.read_text(encoding="utf-8") if path.exists() else
            "# The source's own errors, corrected\n\n"
            "Keyed by the page, the line's ALTO `@ID` and the printed string, "
            "which must stand once on that line. The page keeps the print in "
            "`<sic>` and sets the correction beside it in `<corr>` at the row's "
            "rank; the reading view shows the correction with a lettered note "
            "giving the printed reading. A recognizer's misread is not an "
            "erratum: it is a `gt/ocr/` correction. Written by `harness tei "
            "erratum`.\n\n")
    head = text.split(_ERRATA_HEADER)[0].rstrip("\n") + "\n\n"
    body = "\n".join(f"| {r} | {ln} | {p} | {e.corrected} | {e.status} | {e.by} "
                     f"| {e.note} |" for (r, ln, p), e in sorted(rows.items()))
    new = f"{head}{_ERRATA_HEADER}\n|---|---|---|---|---|---|---|\n{body}\n"
    _errata_table(new, path.name)          # raises before anything is written
    if commit:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8")
    return {"ref": ref, "line": line, "printed": printed, "corrected": corrected,
            "was": was.corrected if was else "", "status": status, "by": by,
            "note": note, "committed": commit}


#: Two printed lines the compositor set the wrong way round. **Not a misread**:
#: `gt/ocr/` keeps the lines in the order the page prints them, which is the
#: order a reader of the paper meets them. The page keeps that order too, each
#: line in a `<seg>`, and a `<listTranspose>` beside them says the text reads the
#: second first; the reading view sets them so, with a lettered note giving the
#: print's order.
TRANSPOSITIONS = "transpositions.md"
_TRANSPOSE_HEADER = "| ref | first | second | status | by | note |"


@dataclass(frozen=True)
class Transposition:
    status: str
    by: str
    note: str

    @property
    def rank(self) -> str:
        return LANG_RANK[self.status]


def transpositions(root: Path = Path(".")) -> dict[tuple[str, str, str], Transposition]:
    """`{(ref, first @ID, second @ID): Transposition}` from
    `rulings/transpositions.md`: `| ref | first | second | status | by | note |`.

    **Keyed by the two lines' ALTO `@ID`s**, an erratum's way: re-cutting a band
    moves nothing. `first` is the line the print sets above, `second` the one
    below it, and the text reads `second` then `first`. The two must be
    consecutive lines of one block, which the generator checks; a row whose lines
    are not reaches nothing, and `tei rulings` says so."""
    path = Path(root) / DIR / TRANSPOSITIONS
    return _transpositions_table(
        path.read_text(encoding="utf-8") if path.exists() else "", path.name)


def _transpositions_table(text: str, name: str
                          ) -> dict[tuple[str, str, str], Transposition]:
    """`transpositions`' rows, parsed out of the table's text, for `errata`'s
    reason: a writer checks the table it is about to write."""
    out: dict[tuple[str, str, str], Transposition] = {}
    for no, (ref, first, second, status, by, note) in _table_rows(text, name, 6):
        where = f"{name}:{no}"
        if not (ref and first and second):
            raise Malformed(f"{where}: ref, first and second are required")
        try:
            ref = norm_ref(ref)
        except ValueError as e:
            raise Malformed(f"{where}: {e}") from e
        if first == second:
            raise Malformed(f"{where}: a line is not transposed with itself")
        if status not in LANG_STATUSES:
            raise Malformed(f"{where}: status {status!r} — one of "
                            f"{', '.join(LANG_STATUSES)}")
        if not _BY.fullmatch(by):
            raise Malformed(f"{where}: by {by!r} — `ed`, or `model:NAME`")
        if by == "ed" and status != "ratified":
            raise Malformed(f"{where}: a transposition by `ed` is a human's act, so "
                            "ratified")
        key = (ref, first, second)
        if key in out or any(k[0] == ref and {first, second} & {k[1], k[2]} for k in out):
            raise Malformed(f"{where}: a line of {ref} is transposed twice")
        out[key] = Transposition(status, by, note)
    return out


def set_transposition(root: Path, ref: str, first: str, second: str, note: str = "",
                      by: str = "ed", commit: bool = False) -> dict:
    """Write (or replace) the ruling that `first` and `second` on `ref` are
    printed transposed, as the editor's (`ed`, ratified). Report-only unless
    `commit`; the table is checked whole before it is written."""
    ref = norm_ref(ref)
    note = unicodedata.normalize("NFD", " ".join(note.split())).replace("|", "/")
    status = "ratified" if by == "ed" else "proposed"
    path = Path(root) / DIR / TRANSPOSITIONS
    before = transpositions(root)
    key = (ref, first, second)
    rows = {**before, key: Transposition(status, by, note)}
    text = (path.read_text(encoding="utf-8") if path.exists() else
            "# Lines the print sets the wrong way round\n\n"
            "Keyed by the page and the two lines' ALTO `@ID`s: `first` is the line "
            "the print sets above, `second` the one below it, and the text reads "
            "`second` then `first`. They must be consecutive lines of one block. "
            "`gt/ocr/` keeps the print's order; the page keeps it too, each line "
            "in a `<seg>`, with a `<listTranspose>` giving the reading order, and "
            "the reading view sets the lines in that order with a lettered note "
            "giving the print's. Written by `harness tei transpose`.\n\n")
    head = text.split(_TRANSPOSE_HEADER)[0].rstrip("\n") + "\n\n"
    body = "\n".join(f"| {r} | {a} | {b} | {t.status} | {t.by} | {t.note} |"
                     for (r, a, b), t in sorted(rows.items()))
    new = f"{head}{_TRANSPOSE_HEADER}\n|---|---|---|---|---|---|\n{body}\n"
    _transpositions_table(new, path.name)  # raises before anything is written
    if commit:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8")
    return {"ref": ref, "first": first, "second": second, "status": status, "by": by,
            "note": note, "was": key in before, "committed": commit}


#: **What one occurrence of an entity's form means**, where no rule may say: the
#: alias is `auto: no` (*bear*, the animal or the verb), several entries claim it,
#: or the form stands inside a longer native name. Keyed as a language override
#: is, by the page, the line's `@ID` and the form as the page sets it, so a
#: re-cut band moves nothing and a corrected line that no longer sets the form
#: leaves the row reaching nothing, which `tei rulings` reports. `entity` is the
#: entry it means (`class:slug`), or `none`: not a mention of anything the store
#: holds (the verb *to bear*, *Mäˊᵋmi* inside *Mäˊᵋmi-piˊlhɪn*).
OCCURRENCES = "occurrences.md"
_OCCURRENCES_HEADER = "| ref | line | form | entity | status | by | note |"
_ENTITY_ID = re.compile(r"[a-z]+:[a-z0-9][a-z0-9-]*")


@dataclass(frozen=True)
class Occurrence:
    entity: str
    status: str
    by: str
    note: str

    @property
    def rank(self) -> str:
        return LANG_RANK[self.status]


def occurrence_form(text: str) -> str:
    """A form as an occurrence row keys it: the page's spelling, NFD, its
    whitespace (a printed line break) one space."""
    return unicodedata.normalize("NFD", " ".join(text.split()))


def occurrences(root: Path = Path(".")) -> dict[tuple[str, str, str], Occurrence]:
    """`{(ref, line @ID, form): Occurrence}` from `rulings/occurrences.md` —
    `| ref | line | form | entity | status | by | note |`. A form that starts on
    one line and runs onto the next is keyed by the line it starts on."""
    path = Path(root) / DIR / OCCURRENCES
    out: dict[tuple[str, str, str], Occurrence] = {}
    for no, (ref, line, form, entity, status, by, note) in _rows(path, 7):
        where = f"{path.name}:{no}"
        if not (ref and line and form and entity):
            raise Malformed(f"{where}: ref, line, form and entity are required")
        try:
            ref = norm_ref(ref)
        except ValueError as e:
            raise Malformed(f"{where}: {e}") from e
        if entity != "none" and not _ENTITY_ID.fullmatch(entity):
            raise Malformed(f"{where}: entity {entity!r} — an entry, `class:slug`, "
                            "or `none`")
        if status not in LANG_STATUSES:
            raise Malformed(f"{where}: status {status!r} — one of "
                            f"{', '.join(LANG_STATUSES)}")
        if not _BY.fullmatch(by):
            raise Malformed(f"{where}: by {by!r} — `ed`, or `model:NAME`")
        if by == "ed" and status != "ratified":
            raise Malformed(f"{where}: a ruling by `ed` is a human's act, so ratified")
        key = (ref, line, occurrence_form(form))
        if key in out:
            raise Malformed(f"{where}: {form!r} on {ref} {line} is ruled twice")
        out[key] = Occurrence(entity, status, by, " ".join(note.split()))
    return out


BLOCKS = "blocks.md"
#: What a `MainZone-Other` band may be ruled. The store's catch-all declines to
#: tell a heading from a table from verse; these are the shapes a rule can then
#: write without reading the page. `attribution` is the informant line a text is
#: told by (`Told by Qoˊtêrg̣ɪn (man) …`), the shape the 1900 *Materials*' rule
#: already writes. `paraphrase` is another author's matter in Bogoras's words,
#: set in the extracts' small type and cited by a note (`2-054`, Jochelson) — a
#: `<quote type="indirect">`, so it is never read as the source's own words.
#: `title` is the work's own title where its text begins (`1-021`'s `THE
#: CHUKCHEE.`), which outranks every heading in it and is none of the ToC's.
#: A table, a gloss list and verse are not here: building rows, entries or lines
#: is a reading of the scan, and is a structure patch (`PATCHES` below).
BLOCK_KINDS = ("p", "quote", "paraphrase", "title", "heading", "attribution")
#: Who proposed a block ruling. `ed` is the editor's own act; a model names
#: itself, so a rewritten contract can find what it ruled under the old one.
_BY = re.compile(r"ed|model:[a-z0-9][a-z0-9.-]*")


@dataclass(frozen=True)
class BlockRuling:
    kind: str
    status: str
    by: str
    #: `band_seen` of the band when it was ruled: the inputs it was judged on.
    seen: str

    @property
    def rank(self) -> str:
        return LANG_RANK[self.status]


def band_seen(lines: list[tuple[str, str]]) -> str:
    """A band's identity as ruled: its lines' `@ID`s and text, in order.

    **A juncture, not an anchor.** The anchor is the first and last `@ID` and
    decides whether a ruling applies; this decides whether someone looks again.
    A typo fixed inside a quotation leaves it a quotation, so a ruling whose band
    has moved still applies, and `tei rulings` lists it as moved."""
    import hashlib
    h = hashlib.sha256()
    for line_id, text in lines:
        h.update(f"{line_id}\0{unicodedata.normalize('NFD', text)}\n".encode())
    return h.hexdigest()[:10]


def blocks(root: Path = Path(".")) -> dict[tuple[str, str, str], BlockRuling]:
    """`{(ref, first line @ID, last line @ID): BlockRuling}` from
    `rulings/blocks.md` — `| ref | first | last | kind | status | by | seen | note |`.

    **Keyed by the band's two end lines**, which `gt/ocr/` never renumbers and
    `gt/zones/` cannot move without moving them: re-cut the band and the ruling
    applies to nothing, and the band asks again (the editor's ruling on keying
    a zone-kind ruling, 2026-12-18). A zone's own id is re-minted on every save
    and is no anchor. `ed` is a human's act and so is never `proposed`.
    """
    path = Path(root) / DIR / BLOCKS
    out: dict[tuple[str, str, str], BlockRuling] = {}
    for no, (ref, first, last, kind, status, by, seen, _note) in _rows(path, 8):
        where = f"{path.name}:{no}"
        if not (ref and first and last and seen):
            raise Malformed(f"{where}: ref, first, last and seen are required")
        try:
            ref = norm_ref(ref)
        except ValueError as e:
            raise Malformed(f"{where}: {e}") from e
        if kind not in BLOCK_KINDS:
            raise Malformed(f"{where}: kind {kind!r} — one of {', '.join(BLOCK_KINDS)}")
        if status not in LANG_STATUSES:
            raise Malformed(f"{where}: status {status!r} — one of "
                            f"{', '.join(LANG_STATUSES)}")
        if not _BY.fullmatch(by):
            raise Malformed(f"{where}: by {by!r} — `ed`, or `model:NAME`")
        if by == "ed" and status != "ratified":
            raise Malformed(f"{where}: a ruling by `ed` is a human's act, so ratified")
        key = (ref, first, last)
        if key in out:
            raise Malformed(f"{where}: {ref} {first}…{last} is ruled twice")
        out[key] = BlockRuling(kind, status, by, seen)
    return out


#: Structure patches: a `MainZone-Other` band's table, list, verse or dialogue,
#: one TEI file each, named by the band's first line `@ID`. **In `tei/`, not
#: here**: a patch is TEI and sits beside the corpus header, the other authored
#: TEI the generator draws on; tracked, where the pages beside it are not.
PATCHES = "tei/patches"
TEI_NS = "http://www.tei-c.org/ns/1.0"
#: What a patch may set at its top. At least one must be structure: a band that
#: is a paragraph, a quotation or a heading is a `blocks.md` row, which needs
#: no reading of the scan.
#: `closer` is what a preface closes with, its `signed` name and its
#: `dateline` (`1-016`): TEI's shape for them, which must end the page's body.
PATCH_STRUCTURE = ("table", "list", "lg", "sp", "closer")
PATCH_TOP = (*PATCH_STRUCTURE, "p", "quote")
#: Every element a patch may hold. **None of the generator's own** — no
#: `<foreign>`, `<rs>`, `<ref>`, `<note>`, `<lb>`: links, forms and note markers
#: are the stores' and the rule's, and the generator writes them into the
#: patch's cells. A patch says where the text breaks, never what it says.
PATCH_ELEMENTS = frozenset((*PATCH_TOP, "row", "cell", "head", "item", "label",
                            "l", "speaker", "trailer", "seg", "signed",
                            "dateline"))
#: `xml:id`, in Clark notation, as lxml keys it.
PATCH_XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
#: Attributes a patch may write. No `@resp` or `@source`: the rank and the
#: provenance are the generator's to write, from the patch's own `status` and
#: file. No `@xml:lang`: a language is `rulings/languages/`'. **An id and a pointer
#: at it, on a `<seg>` only**: an interlinear gloss is a `<seg corresp="#w4">`
#: set under the source word `<seg xml:id="w4">`, which says what lines up with
#: what and nothing about the words. The id is the patch's own. The generator
#: makes it the page's (`ids`' scheme) once the page is built.
PATCH_ATTRS = frozenset(("n", "type", "rend", "role", "rows", "cols",
                         PATCH_XML_ID, "corresp"))
_SEG_ONLY = (PATCH_XML_ID, "corresp")
#: A patch-local id: a plain name, no `.` (the generator joins it to the patch's
#: name with one) and nothing the page's own scheme could be mistaken for.
_LOCAL_ID = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_PATCH_ATTRS = ("ref", "first", "last", "seen", "status", "by")


@dataclass(frozen=True, eq=False)
class Patch:
    status: str
    by: str
    #: `band_seen` of the band when the patch was written against it.
    seen: str
    note: str
    #: The top-level TEI elements, as parsed. `patch.splice` copies them.
    elements: tuple
    #: The file, relative to `tei/`, which every element the patch sets names
    #: as its `@source`.
    source: str

    @property
    def rank(self) -> str:
        return LANG_RANK[self.status]


def patch_dir(root: Path = Path(".")) -> Path:
    return Path(root) / PATCHES


def patches(root: Path = Path(".")) -> dict[tuple[str, str, str], Patch]:
    """`{(ref, first line @ID, last line @ID): Patch}` from `tei/patches/*.xml`.

    Each file is one `<patch>` in the TEI namespace, carrying the band's anchor
    and the rank as attributes — `ref first last seen status by`, and an
    optional `note` — and holding the TEI the band is. **Anchored as a block
    ruling is**, by the band's end lines, so a re-cut band finds no patch and
    asks again. Whether the patch's text is the band's is not checked here, it
    is checked where the band is: `patch.splice`, on every run."""
    d = patch_dir(root)
    out: dict[tuple[str, str, str], Patch] = {}
    if not d.is_dir():
        return out
    for path in sorted(d.glob("*.xml")):
        key, patch = load_patch(path, f"{PATCHES}/{path.name}")
        if key in out:
            raise Malformed(f"{PATCHES}/{path.name}: {key[0]} {key[1]}…{key[2]} "
                            "is patched twice")
        out[key] = patch
    return out


def load_patch(path: Path, where: str) -> tuple[tuple[str, str, str], Patch]:
    """One patch file, checked as `patches` checks every one — so a draft in
    `review/` is held to the store's rules before it can enter it."""
    from lxml import etree
    try:
        doc = etree.parse(str(path), etree.XMLParser(remove_comments=True))
    except etree.XMLSyntaxError as e:
        raise Malformed(f"{where}: {e}") from e
    top = doc.getroot()
    if top.tag != f"{{{TEI_NS}}}patch":
        raise Malformed(f"{where}: the root is <patch> in the TEI namespace")
    ref, first, last, seen, status, by = (top.get(a, "").strip()
                                          for a in _PATCH_ATTRS)
    if not (ref and first and last and seen):
        raise Malformed(f"{where}: ref, first, last and seen are required")
    try:
        ref = norm_ref(ref)
    except ValueError as e:
        raise Malformed(f"{where}: {e}") from e
    if path.stem != first:
        raise Malformed(f"{where}: named for its band's first line, {first}.xml")
    if status not in LANG_STATUSES:
        raise Malformed(f"{where}: status {status!r} — one of "
                        f"{', '.join(LANG_STATUSES)}")
    if not _BY.fullmatch(by):
        raise Malformed(f"{where}: by {by!r} — `ed`, or `model:NAME`")
    if by == "ed" and status != "ratified":
        raise Malformed(f"{where}: a patch by `ed` is a human's act, so ratified")
    if (top.text or "").strip():
        raise Malformed(f"{where}: text outside any element would be lost")
    els = [k for k in top if isinstance(k.tag, str)]
    for k in els:
        if (k.tail or "").strip():
            raise Malformed(f"{where}: text outside any element would be lost")
    names = [etree.QName(k).localname for k in els]
    if bad := [n for n in names if n not in PATCH_TOP]:
        raise Malformed(f"{where}: <{bad[0]}> at the top — one of "
                        f"{', '.join(PATCH_TOP)}")
    if not any(n in PATCH_STRUCTURE for n in names):
        raise Malformed(f"{where}: no {', '.join(PATCH_STRUCTURE)} — a band that "
                        "is only paragraphs or quotations is a rulings/blocks.md row")
    for el in (e for k in els for e in k.iter()):
        if not isinstance(el.tag, str):
            continue
        q = etree.QName(el)
        if q.namespace != TEI_NS or q.localname not in PATCH_ELEMENTS:
            raise Malformed(f"{where}: <{q.localname}> is not a patch's — the "
                            "generator writes links, forms and note markers")
        if bad := sorted(set(el.attrib) - PATCH_ATTRS):
            raise Malformed(f"{where}: <{q.localname} {bad[0]}> — a patch writes "
                            f"only {', '.join(sorted(PATCH_ATTRS))}")
        if q.localname != "seg" and (bad := [a for a in _SEG_ONLY if a in el.attrib]):
            raise Malformed(f"{where}: <{q.localname}> carries "
                            f"{'xml:id' if bad[0] == PATCH_XML_ID else bad[0]} — "
                            "ids and pointers are a <seg>'s alone")
    _check_pointers(els, where)
    return (ref, first, last), Patch(status, by, seen, top.get("note", "").strip(),
                                     tuple(els), f"patches/{path.name}")


def _check_pointers(els, where: str) -> None:
    """A patch's ids and pointers close over the patch: every id a plain local
    name, used once; every `@corresp` naming one of them; every id named. An
    id nothing points at is dead surface, as `ids` holds it on a page."""
    ids: set[str] = set()
    named: set[str] = set()
    for el in (e for k in els for e in k.iter() if isinstance(e.tag, str)):
        if (ident := el.get(PATCH_XML_ID)) is not None:
            if not _LOCAL_ID.fullmatch(ident):
                raise Malformed(f"{where}: xml:id {ident!r} — a plain local name "
                                "(a letter, then letters, digits, _); the generator "
                                "makes it the page's")
            if ident in ids:
                raise Malformed(f"{where}: xml:id {ident!r} is used twice")
            ids.add(ident)
        for tok in (el.get("corresp") or "").split():
            if not tok.startswith("#"):
                raise Malformed(f"{where}: corresp {tok!r} — a pointer is #id, at "
                                "an id in this patch")
            named.add(tok[1:])
    if dangling := sorted(named - ids):
        raise Malformed(f"{where}: corresp #{dangling[0]} names no xml:id in this patch")
    if unnamed := sorted(ids - named):
        raise Malformed(f"{where}: xml:id {unnamed[0]!r} — nothing in the patch "
                        "points at it")


def lang_dir(root: Path = Path(".")) -> Path:
    return shared(root, LANG_DIR)


def _lang_row(path: Path, no: int, form: str, lang: str, status: str) -> str:
    """Check one row; return its `lang` with the codes single-spaced.

    One code, or several — each a language, none repeated, and none of the
    answers that are not languages (`und`, `none`, `mul`). `und`, `none` and `mul`
    stand alone: `mul` written in a row is *translingual*, a form no one language
    owns (the dog-driving calls, 1-147); several codes are a word of each."""
    codes = lang.split()
    alone = len(codes) == 1 and (codes[0] == NOT_FOREIGN or codes[0] in LANGS)
    several = len(codes) > 1 and len(set(codes)) == len(codes) and all(
        c in LANGS and c not in (UNDETERMINED, SEVERAL) for c in codes)
    if form != " ".join(form.split()):
        raise Malformed(f"{path.name}:{no}: {form!r} — a phrase's words, one space "
                        "between each")
    if not form or not (alone or several) or status not in LANG_STATUSES:
        raise Malformed(
            f"{path.name}:{no}: {form!r} {lang!r} {BY_OF.get(status, status)!r} — a "
            f"form; a langs.py code, several space-separated, {UNDETERMINED!r} or "
            f"{NOT_FOREIGN!r}; and `by` one of {', '.join(LANG_BY)}")
    return " ".join(codes)


def tei_lang(lang: str) -> str:
    """What a ruling's `lang` is on the page: the code, or `mul` for several."""
    return SEVERAL if len(lang.split()) > 1 else lang


#: **What a form means, apart from what language it is.** Optional columns,
#: the table's own header saying which it has, always in this order between
#: `status` and `note`. `word` names the row's headword where this spelling is
#: a variant of another the table holds — `Kukuˊlpɪn` for `Kukuˊlpin`, `Čeˊwin`
#: for `Čeˊwɪn`, the printer's `На́рђынен` for `Ӈа́рђынен` — and the headword's
#: own `word` is blank, so a word is one row and its spellings point at it.
#: `gloss` is the page's words for the form, copied as printed: one piece bare
#: (`rich in reindeer`, the page's quote marks dropped), several with the
#: page's marks round each so they stay apart (`“people,” “folk”`).
#: `gloss-note` is the row-writer's own words on what the form is, from what
#: the page says round it. A form is glossed when either is filled, on its own
#: row or its word's. **All three are `#llm` whatever the row's status**:
#: ratifying a row rules its language, and nothing else rises with it. `note`
#: keeps the rest — the quotes that decided the language, and context no
#: definition needs.
_OPTIONAL = ("word", "gloss", "gloss-note")
_FORM_LEAD, _GLOSS_LEAD = ("form", "lang", "by"), ("form",)
_FULL = (*_FORM_LEAD, *_OPTIONAL, "note")


class FormRow(NamedTuple):
    form: str
    lang: str
    status: str
    word: str
    gloss: str
    gloss_note: str
    note: str


def _header(text: str) -> tuple[str, ...]:
    head = next((ln for ln in text.splitlines() if ln.strip().startswith("|")), "")
    return tuple(c.strip() for c in head.strip().strip("|").split("|")) if head else ()


def _shape(cols: tuple[str, ...], lead: tuple[str, ...]) -> bool:
    """`lead`, then any of the optional columns in their order, then `note`."""
    mid = cols[len(lead):-1]
    return (cols[:len(lead)] == lead and cols[-1:] == ("note",)
            and list(mid) == [c for c in _OPTIONAL if c in mid])


def _is_forms(cols: tuple[str, ...]) -> bool:
    return _shape(cols, _FORM_LEAD)


def _is_gloss(cols: tuple[str, ...]) -> bool:
    """A gloss batch: what a form means, laid over a row the store holds —
    no language, so no `lang` or `status`, and at least one optional column."""
    return _shape(cols, _GLOSS_LEAD) and len(cols) > 2


def _row_of(cols: tuple[str, ...], cells: list[str]) -> FormRow:
    d = dict(zip(cols, cells, strict=True))
    return FormRow(d["form"], d.get("lang", ""), _by(d["by"]) if "by" in d else "",
                   d.get("word", ""),
                   d.get("gloss", ""), d.get("gloss-note", ""), d["note"])


def _form_table(text: str, name: str) -> list[tuple[int, FormRow]]:
    """A forms table's rows as `(line, FormRow)`, the optional columns blank
    where the table has none. The width is the header's, and a header of no
    known shape is refused."""
    cols = _header(text)
    if not cols:
        return []
    if not _is_forms(cols):
        raise Malformed(f"{name}: header {' | '.join(cols)!r} — form, lang, by, "
                        f"then any of {', '.join(_OPTIONAL)} in that order, then note")
    return [(no, _row_of(cols, cells))
            for no, cells in _table_rows(text, name, len(cols))]


def _form_rows(path: Path) -> list[tuple[int, FormRow]]:
    if not path.exists():
        return []
    return _form_table(path.read_text(encoding="utf-8"), path.name)


def form_rows(root: Path = Path(".")) -> dict[str, FormRow]:
    """Every row of `forms.md` by form, every column — what `languages` cuts
    down to the language. Unchecked: `languages` is the gate."""
    return {r.form: r for _no, r in _form_rows(lang_dir(root) / LANG_FORMS)}


def headword(rows: dict[str, FormRow], form: str) -> str:
    """The word a spelling belongs to: its row's `word`, or itself."""
    r = rows.get(form)
    return r.word if r is not None and r.word else form


def glossed(row: FormRow, rows: dict[str, FormRow] | None = None) -> bool:
    """Its own gloss or gloss-note, or — given the table — its word's."""
    if row.gloss or row.gloss_note:
        return True
    head = rows.get(row.word) if rows and row.word else None
    return bool(head and (head.gloss or head.gloss_note))


def glossing_row(rows: dict[str, FormRow], form: str) -> FormRow | None:
    """The row whose cells say what `form` means: its own, where they say
    anything, else its word's — or None where neither has a gloss or a
    gloss-note. Its own first: what the page printed for this spelling."""
    r = rows.get(form)
    if r is None:
        return None
    head = rows.get(r.word) if r.word else None
    for c in (r, head):
        if c is not None and (c.gloss or c.gloss_note):
            return c
    return None


def gloss_line(row: FormRow) -> str:
    """What a form means, in one line, for a reader: the book's words in curly
    quotes, then the gloss-note. Both are `#llm`; the line is a reading."""
    return " — ".join(p for p in (f"“{row.gloss}”" if row.gloss else "",
                                  row.gloss_note) if p)


def languages(root: Path = Path(".")) -> dict[str, tuple[str, str]]:
    """`{form: (lang, status)}` from `rulings/languages/forms.md`.

    The form is the lexicon's identity — the exact surface form, NFD, case kept —
    so `Keˊlet` and `keˊlet` are two rulings, as they are two cards."""
    path = lang_dir(root) / LANG_FORMS
    out: dict[str, tuple[str, str]] = {}
    for no, (form, lang, status, *_rest) in _form_rows(path):
        lang = _lang_row(path, no, form, lang, status)
        if form in out:
            raise Malformed(f"{path.name}:{no}: {form!r} is ruled twice")
        out[form] = (lang, status)
    return out


def is_phrase(form: str) -> bool:
    """A form of several words, `Qoˊrên vaˊɪrg̣ɪn`: a row about the run of them."""
    return len(form.split()) > 1


def phrases(root: Path = Path(".")) -> dict[str, tuple[str, str]]:
    """`{phrase: (lang, status)}`, the rows of `forms.md` whose form is several
    words. No token is one, so none rules a word's language; `generate` sets the
    phrase round the words wherever the page prints them in that order, and its
    gloss is the phrase's, not any word's."""
    return {f: v for f, v in languages(root).items() if is_phrase(f)}


def language_overrides(root: Path = Path(".")) -> dict[tuple[str, str, str],
                                                      tuple[str, str]]:
    """`{(page, line @ID, form): (lang, status)}` from `overrides.md` — one
    occurrence ruled apart from its form, `page` book-qualified."""
    path = lang_dir(root) / LANG_OVERRIDES
    out: dict[tuple[str, str, str], tuple[str, str]] = {}
    for no, d in _override_rows(path):
        lang = _lang_row(path, no, d["form"], d["lang"], _by(d["by"]))
        if not d["page"] or not d["line"]:
            raise Malformed(f"{path.name}:{no}: an override needs its page and line")
        key = (d["page"], d["line"], d["form"])
        if key in out:
            raise Malformed(f"{path.name}:{no}: {key} is ruled twice")
        out[key] = (lang, _by(d["by"]))
    return out


#: An override's columns: the five that rule the occurrence, then `gloss` and
#: `gloss-note` if the header has them, as `forms.md` has, then `note`. They are
#: for a form no `forms.md` row may name, the plain-ASCII dog-driving calls of
#: 1-147 (`Ho`, `Tax`), whose meaning has nowhere else to go.
_OVER_LEAD = ("page", "line", "form", "lang", "by")
_OVER_OPTIONAL = ("gloss", "gloss-note")


def _override_rows(path: Path) -> list[tuple[int, dict[str, str]]]:
    """`overrides.md`'s rows as `(line, {column: cell})`, the gloss columns blank
    where the header has none."""
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    cols = _header(text)
    if not cols:
        return []
    mid = cols[len(_OVER_LEAD):-1]
    if (cols[:len(_OVER_LEAD)] != _OVER_LEAD or cols[-1:] != ("note",)
            or list(mid) != [c for c in _OVER_OPTIONAL if c in mid]):
        raise Malformed(f"{path.name}: header {' | '.join(cols)!r} — "
                        f"{', '.join(_OVER_LEAD)}, then any of "
                        f"{', '.join(_OVER_OPTIONAL)} in that order, then note")
    return [(no, {"gloss": "", "gloss-note": ""} | dict(zip(cols, cells, strict=True)))
            for no, cells in _table_rows(text, path.name, len(cols))]


def override_glosses(root: Path = Path(".")) -> dict[str, FormRow]:
    """`{form: FormRow}` for every form an override row glosses, the first row
    that does: what a card and a hover read for a form `forms.md` cannot name.
    The row carries only the form and its two gloss cells."""
    out: dict[str, FormRow] = {}
    for _no, d in _override_rows(lang_dir(root) / LANG_OVERRIDES):
        if (d["gloss"] or d["gloss-note"]) and d["form"] not in out:
            out[d["form"]] = FormRow(d["form"], d["lang"], _by(d["by"]), "",
                                     d["gloss"], d["gloss-note"], d["note"])
    return out


#: **A compound the print sets half in English**, `keˊlᴇ-husband`,
#: `Dog-kavraˊlɪt`. The token is whole on the line, so a handle round it said the
#: English half was Chukchi too. A row names the non-native part, a prefix or a
#: suffix joined by a hyphen. The rest is the form: `tier1_terms` cuts the
#: handle to it, so the language, the lexicon and the page all see `keˊlᴇ`.
#: Which half is English is a reading: `lɪˊê-ran`'s `ran` and `Ot-ᴇnmɪtaˊhɪn`'s
#: `Ot` are dictionary words and Chukchi (`compound_candidates` is the first pass),
#: and a row whose non-native part is `none` records the reading, so the first
#: pass does not ask about it again.
LANG_COMPOUNDS = "compounds.md"


def compounds(root: Path = Path(".")) -> dict[str, str]:
    """`{printed compound: native form}` from `rulings/languages/compounds.md` —
    `| form | non-native | by | note |`, either `by`: the row moves no
    rank, only where the handle ends."""
    path = lang_dir(root) / LANG_COMPOUNDS
    out: dict[str, str] = {}
    for no, (form, other, by, _note) in _rows(path, 4):
        where = f"{path.name}:{no}"
        if by not in LANG_BY:
            raise Malformed(f"{where}: by {by!r} — one of {', '.join(LANG_BY)}")
        if other == NOT_FOREIGN:
            # Read, and wholly native: `lɪˊê-ran`. The row is what keeps the
            # first pass from asking again; the handle is the token as printed.
            native = form
        elif form.startswith(f"{other}-"):
            native = form[len(other) + 1:]
        elif form.endswith(f"-{other}"):
            native = form[:-len(other) - 1]
        else:
            raise Malformed(f"{where}: {other!r} is not a hyphen-joined prefix or "
                            f"suffix of {form!r}")
        if not native or not other:
            raise Malformed(f"{where}: nothing native would be left of {form!r}")
        if form in out:
            raise Malformed(f"{where}: {form!r} is ruled twice")
        out[form] = native
    return out


def compound_candidates(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The first pass over the half-English compounds: every hyphenated Tier-1
    form, not yet ruled, with a part the English lexicon holds. **A flag, not
    a verdict**: Chukchi has `ran`, `Ot`, `not`, `kama`, and a reading decides.
    `{form, count, english, refs}`."""
    from .context import tier1_terms
    from .detectors import _lexicon

    lex, ruled = _lexicon(), compounds(root)
    acc: dict[str, dict] = {}
    for done, ref in enumerate(refs, 1):
        if tick is not None:
            tick(ref, done, len(refs))
        for t in tier1_terms(ref, root, keys=False, printed=True):
            form = t["text"]
            if "-" not in form or form in ruled:
                continue
            parts = form.strip(".,;:").split("-")
            eng = [p for p in parts if p.isascii() and p.isalpha() and len(p) > 1
                   and p.lower() in lex]
            if not eng or len(eng) == len(parts):
                continue
            row = acc.setdefault(form, {"form": form, "count": 0,
                                        "english": " ".join(eng), "refs": []})
            row["count"] += 1
            if ref not in row["refs"]:
                row["refs"].append(ref)
    return sorted(acc.values(), key=lambda r: (-r["count"], r["form"]))


def language_pending(root: Path, refs: list[str], tick=None) -> list[dict]:
    """Every Tier-1 form on `refs` that nothing rules yet, with every place it
    stands: `{form, count, occurrences: [{page, line, chapter, text}]}`, in the
    order the forms first occur.

    **By form, because the question is the form's.** Three quarters of the
    untagged forms are set once, so asking per form costs nothing there, and
    where a form recurs the reader sees all its contexts at once rather than
    one per page visit — which is also how a form set in two languages shows
    itself. `text` is the line with its neighbours, from `gt/ocr/`, so the
    sentence around the form is readable; `line` is the ALTO `@ID` an override
    is keyed by. A form ruled, overridden at that occurrence, or given a single
    language by its ratified aliases is not pending.
    """
    from .entities import alias_index, alias_langs, load

    forms, over = languages(root), language_overrides(root)
    aliases = alias_langs(alias_index(load(root)))
    return _occurrences(
        root, refs, lambda form, page, lid: not (
            (page, lid, form) in over or form in forms or form in aliases),
        near=1, tick=tick)


def gloss_pending(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The gloss pass's worklist: every form `forms.md` rules that stands on
    `refs` and is not glossed — neither `gloss` nor `gloss-note` — with every
    place it stands, as `language_pending` gives them, and the row's `lang` and
    `note`, which the reader keeps the language's quotes of and may cut down.

    Two lines either side rather than one: a gloss is often the sentence
    before the form, where a language is the line it stands on. A form whose
    every occurrence is on another text's pages is that text's to read.

    **Only a native form is asked about**: one whose ruling names a Tier-1
    language. `rôle` (`none`), `Hälfte` in a German title, `l’Académie` in a
    French one: the book glosses none of them, and the gloss is of the
    notation's forms, not of every word a detector caught.

    **By word, not by spelling.** A row whose `word` names its headword is
    asked about as that word: its occurrences join the headword's, each saying
    which `spelling` it is, so the reader sees every spelling at once and
    glosses the word once. The word is listed even where only a variant stands
    on these pages."""
    from .langs import is_tier1
    every = form_rows(root)
    rows = {f: r for f, r in every.items() if any(is_tier1(c) for c in r.lang.split())}

    def wanted(form, _p, _l):
        head = every.get(headword(every, form))
        return form in rows and head is not None and not glossed(head)

    from .generate import phrase_matcher
    matcher = phrase_matcher({f: (r.lang, r.status) for f, r in rows.items()
                              if is_phrase(f) and not glossed(r, every)})
    out: dict[str, dict] = {}
    for f in _occurrences(root, refs, wanted, near=2, tick=tick, phrases=matcher):
        head = headword(every, f["form"])
        r = every[head]
        w = out.setdefault(head, {"form": head, "spellings": [], "occurrences": [],
                                  "lang": r.lang, "status": r.status, "note": r.note})
        w["spellings"].append(f["form"])
        w["occurrences"] += [{**o, "spelling": f["form"]} for o in f["occurrences"]]
    for w in out.values():
        w["count"] = len(w["occurrences"])
    return list(out.values())


def _occurrences(root: Path, refs: list[str], wanted, near: int,
                 tick=None, phrases=None) -> list[dict]:
    """`{form, count, occurrences}` for every Tier-1 form on `refs` that
    `wanted(form, page, line @ID)` keeps, `near` lines either side. `phrases` is
    a `generate.phrase_matcher`: a phrase is no handle, so its words are found
    in order over the page's lines, and it stands on the line it opens on."""
    from .apparatus import folio_index, folio_of
    from .context import tier1_terms
    from .layout import stem_for
    from .lines import page_lines
    from .readings import text_source
    from .state import load_toc, toc_containing
    from .text import book

    toc = load_toc(root)
    titles = {e["id"]: e["title"] for e in toc}
    fidx = folio_index(root)
    acc: dict[str, dict] = {}
    for done, ref in enumerate(refs, 1):
        if tick is not None:
            tick(ref, done, len(refs))
        terms = tier1_terms(ref, root, keys=False)
        if not terms:
            continue
        page = stem_for(ref, root)
        path = text_source(ref, root)[0]
        recs = page_lines(path, root, ref=ref) if path.exists() else []  # a plate
        order = [r["index"] for r in recs]
        by_idx = {r["index"]: r for r in recs}
        if phrases is not None:
            texts = [unicodedata.normalize("NFD", by_idx[i].get("text") or "")
                     for i in order]
            starts, at = [], 0
            for s in texts:
                starts.append(at)
                at += len(s) + 1
            full = "\n".join(texts)
            terms = [*terms, *({"text": " ".join(m.group().split()),
                                "line": order[bisect_right(starts, m.start()) - 1]}
                               for m in phrases.finditer(full))]
        open_ = toc_containing(toc, folio_of(ref, fidx))
        chapter = " › ".join(titles[i] for i in open_ if i in titles)
        for t in terms:
            form = unicodedata.normalize("NFD", t["text"])
            rec = by_idx.get(t["line"])
            lid = rec.get("line_id") if rec else t["line"]
            if not wanted(form, page, lid):
                continue
            at = order.index(t["line"]) if t["line"] in order else -1
            around = [by_idx[order[j]].get("text") or ""
                      for j in range(at - near, at + near + 1)
                      if 0 <= j < len(order)] if at >= 0 else []
            acc.setdefault(form, {"form": form, "occurrences": []})["occurrences"].append(
                {"page": page, "line": lid, "chapter": chapter,
                 "text": " / ".join(s for s in around if s) if rec else
                         book(root).captions(ref)[lid.removeprefix("fig:")]["text"]})
    out = list(acc.values())
    for f in out:
        f["count"] = len(f["occurrences"])
    return out


_FORMS_HEAD = """# Languages: one ruling per form

Which language each Tier-1 form is in, wherever it stands. `lang` is a code from
`harness/langs.py`; several, space-separated, for a word of each (the page says
`mul`); `und` where the book names no language for it; or `none` for a form that
is not foreign at all. `by` says whose ruling the row is: `llm`, a model's
reading, which the TEI carries at `#llm` and no review is coming to raise; `ed`,
the editor's own, carried at `#gt`. `word` is blank, or names the row this spelling is a
variant of, whose own `word` is blank: the word is that row, and its gloss is
every spelling's. `gloss` is the gloss the page prints for the form, in the
book's own words; `gloss-note` says what the form is in the row-writer's, from
what the page says round it. Any of the three may be blank, and all stand at
`#llm` whatever `by` says. `note` quotes what decided the language, and
keeps any context left over. Read by `harness/rulings.py`; gated by
`lexicon check`.

| form | lang | by | word | gloss | gloss-note | note |
|---|---|---|---|---|---|---|
"""
_OVER_HEAD = """# Languages: one ruling per occurrence

An occurrence ruled apart from its form — the same form set in another language
on this line. `page` is book-qualified, `line` the ALTO `@ID` in `gt/ocr/`.
Wins over the form's row and over an entity alias's language.

| page | line | form | lang | by | note |
|---|---|---|---|---|---|
"""


#: A quoted basis in a note: straight double quotes.
_QUOTE = re.compile(r'"([^"]+)"')
#: Where a reader elides inside a quote; each piece must be the book's.
_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…)\s*")


def _book_text(root: Path) -> tuple[str, str, str]:
    """`gt/ocr/`, every page, as one string three times: lines joined by a
    space; with a line-end hyphen closed; and with it kept and the space dropped
    (`entrance-` / `room`, a compound's own hyphen at the break) — so a quote is
    found whichever way the reader rejoined a broken word. Whitespace collapsed,
    NFD, casefolded: a reader who starts a quote mid-sentence lowercases its
    first word, and that is not a misquotation."""
    from .layout import stem_for
    from .lines import page_lines
    from .paths import all_refs
    spaced, closed, kept = [], [], []
    for ref in all_refs(root, "gt/ocr"):
        alto = Path(root) / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
        lines = [r.get("text") or "" for r in page_lines(alto, root, ref=ref)]
        spaced.append(" ".join(lines))
        closed.append(re.sub(r"-\s+(?=\S)", "", " ".join(lines)))
        kept.append(re.sub(r"-\s+(?=\S)", "-", " ".join(lines)))
    return tuple(_norm(" ".join(t)) for t in (spaced, closed, kept))


#: `lexicon pending` joins a line to its neighbours with ` / `, so a reader quoting
#: across a line break copies the marker. It is not the book's; read it as the
#: space the book text joins lines with. Fragments cut to dodge it were what the
#: gate taught before this: `"Its" "Russian name, мака (maˊka)"`.
_LINE_MARK = re.compile(r"\s+/\s+")


def _norm(s: str) -> str:
    return " ".join(_LINE_MARK.sub(" ", unicodedata.normalize("NFD", s)).casefold().split())


def quotes(note: str) -> list[str]:
    """The straight-quoted spans of a note, normalized as the book text is."""
    return [_norm(q) for q in _QUOTE.findall(note)]


def unprinted(gloss: str, book: tuple[str, ...]) -> bool:
    """True when a form row's gloss is not, word for word, in `gt/ocr/`.

    A floor like `unquoted`, not a pairing: the book printing these words says
    nothing about whether they gloss this form, which stays the row-writer's
    reading at the row's rank. Pieces the page gives apart are joined by `…`,
    and each must be the book's on its own. `pending`'s ` / ` line marker is
    not the book's: a gloss carrying one is refused, where a note's quote may
    keep it, because the gloss is what the reader is shown."""
    if _LINE_MARK.search(gloss):
        return True
    pieces = [_norm(p) for p in _ELLIPSIS.split(gloss) if p.strip()]
    return any(not any(p in b for b in book) for p in pieces)


def unquoted(note: str, form: str, book: tuple[str, ...]) -> bool:
    """True when the note quotes nothing the book prints: no straight-quoted span
    whose every piece (between ellipses) stands in `gt/ocr/`, of three words or
    more — or two, where the span holds the form itself, `"(Eskimo, Iqaˊluwhak)"`.

    **It raises a floor and proves nothing.** A note that must quote a sentence
    cannot be written without one in hand, which is what the first wave lacked:
    five readers of seven wrote every row by script, `ckt` and one stock note for
    fifty forms. But a common phrase pasted into every row would pass, so the
    merge also counts how many rows share each quote, for the coordinator."""
    f = _norm(form)
    for q in _QUOTE.findall(note):
        pieces = [_norm(p) for p in _ELLIPSIS.split(q) if p.strip()]
        words = sum(len(p.split()) for p in pieces)
        if (words >= 3 or (words >= 2 and any(f in p for p in pieces))) and all(
                any(p in b for b in book) for p in pieces):
            return False
    return True


def merge_language_batches(root: Path, paths: list[Path], commit: bool = False) -> dict:
    """A reader's batch files into the store, at `proposed` and nothing higher.

    A batch is the two tables of the store's own shape, one reader's, in its own
    file — so readers working in parallel never write one file, and what a reader
    proposed can be read whole before it is merged. **Refused whole, not row by
    row**: a malformed row, a `ratified` row (a reader cannot ratify), a form
    the store or another batch already rules, or **a note that quotes nothing the
    book prints** (`unquoted`), and nothing is written.

    The last was measured, not supposed. In the first wave five readers of seven
    wrote every row by script — `ckt` and one stock note for fifty forms — and
    then reported rulings the file did not hold: `yaraˊwučɪn` `kpy`, `rôle`
    `none`, `ūˊlaq` `ypk`, all `ckt` on disk. A note that must quote the sentence
    that decided its row cannot be written without that sentence in hand.
    """
    from .atomic import write_atomic
    book = _book_text(root)
    have_f, have_o = languages(root), language_overrides(root)
    store = lang_dir(root) / LANG_FORMS
    stored = {r.form: (no, r) for no, r in _form_rows(store)}
    new_f: dict[str, FormRow] = {}
    new_o: dict[tuple[str, str, str], tuple[str, str, str]] = {}
    new_g: dict[str, FormRow] = {}
    errors: list[str] = []
    for p in paths:
        p = Path(p)
        text = p.read_text(encoding="utf-8")
        tables = [t.lstrip() for t in text.split("\n\n") if t.lstrip().startswith("|")]
        for tbl in tables:
            cols = _header(tbl)
            try:
                if _is_forms(cols):
                    kind, rows = "form", _form_table(tbl, p.name)
                elif cols == _OVER_COLS:
                    kind, rows = "override", _table_rows(tbl, p.name, len(cols))
                elif _is_gloss(cols):
                    kind, rows = "gloss", [(no, _row_of(cols, c)) for no, c
                                           in _table_rows(tbl, p.name, len(cols))]
                else:
                    raise Malformed(f"{p.name}: header {' | '.join(cols)!r} is no "
                                    "table this store takes")
            except Malformed as e:
                errors.append(str(e))
                continue
            for no, cells in rows:
                if kind == "gloss":
                    errors += _gloss_row(p.name, cells, stored, new_g, book)
                    continue
                if kind == "form":
                    form, lang, status, word, gloss, gloss_note, note = cells
                else:
                    (page, line, form, lang, by, note), gloss = cells, ""
                    status = _by(by)
                try:
                    lang = _lang_row(p, no, form, lang, status)
                except Malformed as e:
                    errors.append(f"{p.name}: {e}")
                    continue
                if status != "proposed":
                    errors.append(f"{p.name}: {form!r} arrives by {BY_OF.get(status, status)!r} — a batch is a model's, `by: llm`; only the "
                                  "editor writes `ed`")
                elif unquoted(note, form, book):
                    errors.append(f"{p.name}: {form!r}: the note quotes nothing the "
                                  "book prints — put the words that decided it, three "
                                  "or more, in straight double quotes as the page "
                                  "sets them")
                elif unprinted(gloss, book):
                    errors.append(_UNPRINTED.format(p.name, form))
                elif kind == "form" and (form in have_f or form in new_f):
                    errors.append(f"{p.name}: {form!r} is already ruled")
                elif kind == "form":
                    new_f[form] = FormRow(form, lang, status, word, gloss, gloss_note,
                                          note)
                elif (page, line, form) in have_o or (page, line, form) in new_o:
                    errors.append(f"{p.name}: {(page, line, form)} is already ruled")
                else:
                    new_o[(page, line, form)] = (lang, status, note)
    # Rows go in the store's own shape, and a column the store lacks has
    # nowhere to put what a batch wrote in it.
    # A store with no table yet (its prose head alone) takes the full shape, as a
    # missing one does: an empty header would write every row as `|  |`.
    cols = (_header(store.read_text(encoding="utf-8")) if store.exists() else ()) or _FULL
    lacking = sorted({c for r in [*new_f.values(), *new_g.values()]
                      for c, v in (("word", r.word), ("gloss", r.gloss),
                                   ("gloss-note", r.gloss_note)) if v and c not in cols})
    if lacking:
        errors.append(f"{LANG_FORMS} lacks a column a batch row fills — add "
                      f"{', '.join(lacking)} to its header")
    errors += _word_errors({**{f: r for f, (_no, r) in stored.items()}, **new_f, **new_g},
                           {*new_f, *new_g})
    if commit and not errors and (new_f or new_o or new_g):
        if new_g:
            lines = store.read_text(encoding="utf-8").splitlines()
            for form, r in new_g.items():
                lines[stored[form][0] - 1] = _form_line(r, cols)
            write_atomic(store, "\n".join(lines) + "\n")
        d = lang_dir(root)
        over = d / LANG_OVERRIDES
        ocols = (_header(over.read_text(encoding="utf-8")) if over.exists() else ()
                 ) or _OVER_COLS
        for name, head, shape, rows in (
                (LANG_FORMS, _FORMS_HEAD, cols,
                 [_form_line(r, cols) for r in new_f.values()]),
                (LANG_OVERRIDES, _OVER_HEAD, ocols,
                 ["| " + " | ".join({"page": pg, "line": ln, "form": f, "lang": lang,
                                     "by": BY_OF.get(s, s), "note": n}.get(c, "")
                                    for c in ocols)
                  + " |" for (pg, ln, f), (lang, s, n) in new_o.items()])):
            if not rows:
                continue
            path = d / name
            old = path.read_text(encoding="utf-8") if path.exists() else head
            if not _header(old):
                # The prose head and no table under it: the rows need a header.
                old = (old.rstrip("\n") + "\n\n| " + " | ".join(shape) + " |\n|"
                       + "---|" * len(shape))
            write_atomic(path, old.rstrip("\n") + "\n" + "\n".join(rows) + "\n")
    return {"forms": len(new_f), "overrides": len(new_o), "glossed": len(new_g),
            "errors": errors,
            "committed": bool(commit and not errors and (new_f or new_o or new_g))}


_OVER_COLS = ("page", "line", "form", "lang", "by", "note")
_UNPRINTED = ("{}: {!r}: the gloss is not the book's words — copy it as the page "
              "prints it, put your own words in gloss-note, or leave it blank")


def _batch_lang_rows(p: Path) -> list[tuple[str, str, str]]:
    """`(form, lang, note)` for every language row of a batch file, its forms
    and overrides tables told apart by header, never by width; a gloss table
    rules no language and gives none. Unchecked, and a table it cannot read is
    skipped: this is for the nets, and the merge is the gate."""
    out = []
    for tbl in (t.lstrip() for t in p.read_text(encoding="utf-8").split("\n\n")):
        cols = _header(tbl)
        try:
            if _is_forms(cols):
                out += [(r.form, r.lang, r.note) for _no, r in _form_table(tbl, p.name)]
            elif cols == _OVER_COLS:
                out += [(c[2], c[3], c[5])
                        for _no, c in _table_rows(tbl, p.name, len(cols))]
        except Malformed:
            continue
    return out


def _form_line(r: FormRow, cols: tuple[str, ...]) -> str:
    cell = {"form": r.form, "lang": r.lang, "by": BY_OF.get(r.status, r.status),
            "word": r.word,
            "gloss": r.gloss, "gloss-note": r.gloss_note, "note": r.note}
    return "| " + " | ".join(cell[c] for c in cols) + " |"


def _word_errors(rows: dict[str, FormRow], changed: set[str]) -> list[str]:
    """A changed row's `word` names a row the table holds, not itself, and one
    whose own `word` is blank: a word is its headword's row, one step away,
    so no chain of variants has to be walked to find it. A row others name
    as their word may not itself become a variant."""
    out = []
    for f in sorted(changed):
        w = rows[f].word
        if not w:
            continue
        if w == f:
            out.append(f"{f!r}: its word is itself — leave `word` blank")
        elif w not in rows:
            out.append(f"{f!r}: its word {w!r} is no row of {LANG_FORMS}")
        elif rows[w].word:
            out.append(f"{f!r}: its word {w!r} is itself a spelling of "
                       f"{rows[w].word!r} — name that")
    for f in sorted(changed):
        if rows[f].word and (named := [g for g, r in rows.items() if r.word == f]):
            out.append(f"{f!r} is the word of {named[0]!r}, so it is a headword "
                       "and cannot be a spelling of another")
    return out


def _gloss_row(name: str, row: FormRow, stored: dict, new_g: dict,
               book: tuple[str, ...]) -> list[str]:
    """One row of a gloss batch, `| form | word | gloss | gloss-note | note |`
    (any of the middle three), laid over the stored row it names; the errors it
    raises, none if it is taken.

    **A blank cell leaves the stored one as it is**, so a reader writes only
    what it has to say. A gloss row names a form `forms.md` already rules — the
    language comes first. A `word` makes the row a spelling of that headword
    (`_word_errors` holds it to one). The gloss must be the book's words. The
    note may be cut down to what no definition needs, but every quote that
    decided the language stays in it, and a ratified row's note is the editor's
    and is not rewritten. Nothing here touches `lang` or `status`."""
    form, word, gloss, gloss_note, note = (row.form, row.word, row.gloss,
                                           row.gloss_note, row.note)
    where = f"{name}: {form!r}"
    if form not in stored:
        return [f"{where} is not ruled — a gloss goes on a row forms.md holds"]
    if form in new_g:
        return [f"{where} is glossed twice"]
    if not (word or gloss or gloss_note or note):
        return [f"{where}: the row says nothing — a word, a gloss, a gloss-note or "
                "a note"]
    if unprinted(gloss, book):
        return [_UNPRINTED.format(name, form)]
    _no, old = stored[form]
    if note and note != old.note:
        if old.status != "proposed":
            return [f"{where}: the row is the editor's (`by: ed`) — so is its note, "
                    "and stays as it is; leave the cell blank"]
        if lost := [q for q in _QUOTE.findall(old.note) if f'"{q}"' not in note]:
            return [f"{where}: the note drops a quote that decided its language: "
                    f'"{lost[0]}" — keep every quote, cut only what is not one']
    new_g[form] = old._replace(word=word or old.word, gloss=gloss or old.gloss,
                               gloss_note=gloss_note or old.gloss_note,
                               note=note or old.note)
    return []


def shared_quotes(paths: list[Path], over: int = 3) -> list[dict]:
    """Every quote more than `over` rows of the batch files carry, most first.

    A quote many rows share is either a list's heading, which is right, or a
    stock phrase pasted down a file, the failure `unquoted` cannot see. **The
    coordinator's to read, never the reader's**: it sat in `lexicon propose`'s
    report, and readers took it for a fault and cut the heading out of the rows it
    decided, leaving a bare gloss that named no language."""
    seen: dict[str, int] = {}
    for p in paths:
        for _form, _lang, note in _batch_lang_rows(Path(p)):
            for q in set(quotes(note)):
                seen[q] = seen.get(q, 0) + 1
    return [{"quote": q, "rows": n}
            for q, n in sorted(seen.items(), key=lambda kv: -kv[1]) if n > over]


# --- the coordinator's nets ----------------------------------------------------
#
# A reader may never decide from a form's spelling, or from a people merely named
# near it. These look at both anyway — after the reader, as a second witness, to
# put a `ckt` ruling in front of a human where either disagrees. A flag is a
# question; nothing here changes a row.


#: A sort carried by at most this many forms ruled Chukchee is rare in Chukchee.
RARE_IN_CKT = 2


def key_sorts(root: Path = Path(".")) -> list[str]:
    """The sorts of the p. 10 key, NFD, from `edition/alphabet.json`. The spirant
    series (`b'`, `p'` …) is left out: no instance is confirmed corpus-wide, and a
    bare `'` is an English apostrophe as often as a sort.

    **Not the *Mythology* key's absences**, which were tried first: that key
    glosses no plain `g`, and plain `g` is 15 of the corpus's 549 g's (`lexicon
    marks`) and attested in Chukchee — uncommon, not absent. What a key glosses
    is not what a language uses; a census of the rulings is (`sort_census`)."""
    import json
    p = Path(root) / "edition" / "alphabet.json"
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return [unicodedata.normalize("NFD", s["sort"]) for s in data.get("sorts", [])
            if not s["sort"].endswith("'")]


def sort_census(forms: dict[str, set[str]], sorts: list[str]) -> dict[str, dict]:
    """`{sort: {"ckt": n, "other": m}}` — how many distinct forms ruled Chukchee,
    and how many ruled any other language, carry each sort. `forms` maps a form to
    the codes it is ruled in, anywhere: store or batch, form row or override."""
    out = {s: {"ckt": 0, "other": 0} for s in sorts}
    for form, langs in forms.items():
        for s in sorts_in(form, sorts):
            if "ckt" in langs:
                out[s]["ckt"] += 1
            if langs - {"ckt", UNDETERMINED, NOT_FOREIGN}:
                out[s]["other"] += 1
    return out


def sorts_in(form: str, sorts: list[str]) -> list[str]:
    """Which of `sorts` the form holds. A sort matches only where no combining
    mark follows it, so plain `g` is not found in `g̣`, nor `c` in `č`."""
    f = unicodedata.normalize("NFD", form).casefold()
    hits = []
    for s in sorts:
        s_ = s.casefold()
        at = f.find(s_)
        while at >= 0:
            nxt = f[at + len(s_):at + len(s_) + 1]
            if not (nxt and unicodedata.combining(nxt)):
                hits.append(s)
                break
            at = f.find(s_, at + 1)
    return hits


def _peoples() -> re.Pattern:
    """Every people or language `langs.py` names but the Chukchee, as a pattern —
    the book's terms included, from the names' own parentheses."""
    words = set()
    for code, (name, _t) in LANGS.items():
        if code in ("ckt", "und", "mul"):
            continue
        words |= {w for w in re.findall(r"[A-Z][a-z]+", name)
                  # `Even` is the modern name in "Lamut (Even)", and an English
                  # word opening a sentence; the book says Lamut.
                  if w not in ("Southern", "Chukchi", "Chukchee", "Even")}
    return re.compile(r"\b(" + "|".join(sorted(words)) + r")\w*")


def audit(root: Path, paths: list[Path]) -> dict:
    """The coordinator's nets over batch files, for a human to read:

    - `rare_sorts` — a `ckt` ruling on a form holding a sort that at most
      `RARE_IN_CKT` forms ruled Chukchee carry, and other languages carry more —
      from a census of every ruling, store and batches together (`sort_census`).
      The census is the readers' own rulings, so it can single out an outlier and
      cannot prove a pattern; it is how a dropped mark (`naˊrgɪn` for `naˊrg̣ɪn`)
      shows itself, as a frequency did in the ground-truth pass;
    - `beside_another_people` — a `ckt` ruling where a context line names another
      people or language (often right: Bogoras gives the neighbour's form beside
      the Chukchee one);
    - `shared_quotes` — a quote more than three rows carry.
    """
    sorts, peoples = key_sorts(root), _peoples()
    rows = [r for p in paths for r in _batch_lang_rows(Path(p))]
    nfd = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731
    ruled: dict[str, set[str]] = {}
    for f, (lang, _st) in languages(root).items():
        ruled.setdefault(nfd(f), set()).update(lang.split())
    for (_pg, _ln, f), (lang, _st) in language_overrides(root).items():
        ruled.setdefault(nfd(f), set()).update(lang.split())
    for f, lang, _ in rows:
        ruled.setdefault(nfd(f), set()).update(lang.split())
    census = sort_census(ruled, sorts)
    ckt = {nfd(f) for f, lang, _ in rows if "ckt" in lang.split()}
    by_sort = []
    for f, lang, _ in rows:
        if "ckt" not in lang.split():
            continue
        rare = [f"{s} ({census[s]['ckt']} ckt, {census[s]['other']} other)"
                for s in sorts_in(f, sorts)
                if census[s]["ckt"] <= RARE_IN_CKT and census[s]["other"] > census[s]["ckt"]]
        if rare:
            by_sort.append({"form": f, "sorts": "; ".join(rare)})
    from .paths import all_refs
    near = []
    for f in language_pending(root, all_refs(root, "gt/ocr")):
        if f["form"] in ckt:
            named = sorted({m.group(1) for o in f["occurrences"]
                            for m in peoples.finditer(o["text"])})
            if named:
                near.append({"form": f["form"], "names": " ".join(named),
                             "contexts": f["count"]})
    return {"rare_sorts": by_sort, "beside_another_people": near,
            "shared_quotes": shared_quotes(paths)}


# ------------------------------------------------------------- what still applies

@dataclass
class Consulted:
    """The ruling keys a generator run consulted — the collector `generate.build`
    fills when handed one. **The generator is the only witness of "applies"**: a
    ruling is live where the rule that reads it reached it, and any second
    derivation of the same question here could agree with itself and not with the
    page."""

    hyphens: set[str] = field(default_factory=set)
    notes: set[tuple[str, str]] = field(default_factory=set)
    forms: set[str] = field(default_factory=set)
    overrides: set[tuple[str, str, str]] = field(default_factory=set)
    #: `{(ref, first, last): band_seen now}` — the band a block ruling reached,
    #: and what it holds today, against the `seen` it was ruled on.
    blocks: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: The bands the generator left unresolved, with the anchor and `seen` a
    #: ruling on each would be written against: `tei blocks`' worklist.
    asked: list[dict] = field(default_factory=list)
    #: `{ref: (verdict, basis)}` for every gap the generator judged, keyed by the
    #: page after it: `tei gaps`' worklist, and `rulings/seams.md`'s anchors.
    gaps: dict[str, tuple[str, str]] = field(default_factory=dict)
    #: `{ref: (first, last)}` — what the page's first and last text-setting band
    #: resolved to: a prose label, or for `MainZone-Other` the ruled kind,
    #: `heading`, `patch` or `unresolved`. `tei gaps --edges`' census.
    edges: dict[str, tuple[str, str]] = field(default_factory=dict)
    #: `{(ref, first, last): band_seen now}` — the band a patch was spliced into.
    patches: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: `{(ref, first, last): why}` — a patch whose band the generator reached and
    #: whose splice it refused: the text differs, or a link crosses a cell.
    refused: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: `{(ref, first, last): (marked-up text, band_seen)}` for every band no
    #: block ruling answered — what a patch for it is checked against
    #: (`tei patch`).
    bands: dict[tuple[str, str, str], tuple[str, str]] = field(default_factory=dict)
    #: `{(ref, line, printed)}` — the errata the generator set as `<choice>`.
    errata: set[tuple[str, str, str]] = field(default_factory=set)
    #: `{(ref, line, printed): why}` — an erratum whose line the generator
    #: reached and could not set: the string stands twice, or a span crosses it.
    errata_refused: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: `{(ref, line, form)}` — the occurrence rulings the generator applied.
    occurrences: set[tuple[str, str, str]] = field(default_factory=set)
    #: `{(ref, line, form): why}` — a ruling the generator reached and could not
    #: apply: an entry named on a form that is part of a longer native name.
    occurrences_refused: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: `{(ref, first, second)}` — the transpositions the generator set.
    transpositions: set[tuple[str, str, str]] = field(default_factory=set)
    #: `{(ref, first, second): why}` — a transposition whose lines the generator
    #: reached and could not set: not consecutive in one block, or markup crosses
    #: a line's edge.
    transpositions_refused: dict[tuple[str, str, str], str] = field(default_factory=dict)


#: What a dead row costs, by kind. A dead hyphen, note or form row applies to
#: nothing and its question comes back on its own, so it is a report. **A dead
#: override does not ask again — it answers differently**: lookup falls through to
#: the form table, which is the answer the override was written to correct, so it
#: is an error. A dead block ruling's band is unresolved again and says so on the
#: page, so it reports, and so does a dead or refused patch. A dead erratum is an
#: error for the override's reason: the misprint reads as printed, and nothing
#: asks about it again. A dead occurrence ruling reports: its question comes
#: back on the page as a candidate.
DEAD_COSTS = {"hyphen": "report", "note": "report", "form": "report",
              "override": "error", "block": "report",
              "seam": "report", "patch": "report", "erratum": "error",
              "occurrence": "report", "transposition": "error"}


def _consult(root: Path, refs: list[str], tick=None) -> tuple[Consulted, list[dict]]:
    """Build each page in memory with a collector: what the rules reached, and the
    pages they could not build. Writes nothing."""
    from .generate import Unready, build, stores
    used = Consulted()
    sh = stores(root)
    unbuilt = []
    for done, ref in enumerate(refs, 1):
        try:
            build(ref, root, sh, consulted=used)
        except Unready as e:
            unbuilt.append({"ref": ref, "why": str(e)})
        if tick is not None:
            tick(ref, done, len(refs))
    return used, unbuilt


def block_pending(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The `MainZone-Other` bands no ruling answers, each with the `first`,
    `last` and `seen` a `rulings/blocks.md` row is written against. The generator's
    own list: a band it resolved by the ToC, or by a ruling, is not here."""
    used, _ = _consult(root, refs, tick)
    return used.asked


#: The edge kinds a seam's witnesses read. `zones opens` measures, and
#: `generate._zone_opens` reads the label of, the first band among these; a page
#: opening on anything else is one neither witness looks at.
WITNESSED = frozenset({"MainZone-P", "MainZone-Continued", "MainZone-Quote"})


def seam_edges(root: Path, refs: list[str], tick=None) -> list[dict]:
    """Every gap with the bands either side of it: what the page before closes on
    and the page after opens on — a prose label, or for `MainZone-Other` what the
    generator resolved it to — with the seam's verdict and basis, and `witnessed`
    false where either side is a band the witnesses do not read. Settled gaps
    included: a `fresh` by the label alone is the case this exists to show, the
    label then being a band further down. The generator's own record
    (`Consulted.edges`, `Consulted.gaps`)."""
    from .generate import text_neighbour
    from .zones import load_splits
    splits = load_splits(root)
    prevs = {ref: text_neighbour(ref, root, -1, splits) for ref in refs}
    # A named page's predecessor is built too: its last band is half the gap.
    used, _ = _consult(root, sorted(set(refs) | {p for p in prevs.values() if p}),
                       tick)
    rows = []
    for ref in refs:
        if ref not in used.gaps:
            continue
        prev = prevs[ref]
        closes = used.edges.get(prev, ("", ""))[1] if prev else ""
        opens = used.edges.get(ref, ("", ""))[0]
        verdict, basis = used.gaps[ref]
        rows.append({"ref": ref, "prev": prev, "prev_closes": closes or "—",
                     "opens_on": opens or "—",
                     "witnessed": closes in WITNESSED and opens in WITNESSED,
                     "verdict": verdict or "unsettled", "basis": basis})
    return rows


def dead(root: Path, refs: list[str], tick=None) -> dict:
    """Every ruling the generator joins whose anchor no longer resolves.

    Builds each page in memory with a `Consulted` collector — the generator's own
    reading of which rulings applied — and lists every row it never reached.
    `refs` should be every generatable page: a ruling consulted only on a page left
    out reads as dead. Writes nothing.
    """
    used, unbuilt = _consult(root, refs, tick)
    from .entities import load
    from .generate import captions_marked
    from .paths import all_refs
    from .text import held
    store = load(root)
    with held():
        for ref in set(all_refs(root, "gt/fig")) - set(refs):
            captions_marked(ref, root, used, store)    # a plate: captions and no page
    rows = []
    for tok in hyphens(root):
        if tok not in used.hyphens:
            rows.append({"kind": "hyphen", "key": tok, "cost": DEAD_COSTS["hyphen"],
                         "why": "no line-end break folds to this word"})
    for tok in sorted(hyphen_joins(root) - used.hyphens):
        rows.append({"kind": "hyphen", "key": tok, "cost": DEAD_COSTS["hyphen"],
                     "why": "no line break without a hyphen splits this word"})
    for ref, line in sorted(note_runovers(root)):
        if (ref, line) not in used.notes:
            rows.append({"kind": "note", "key": f"{ref} {line}",
                         "cost": DEAD_COSTS["note"],
                         "why": "this line heads no markerless note"})
    for form in languages(root):
        if form not in used.forms:
            rows.append({"kind": "form", "key": form, "cost": DEAD_COSTS["form"],
                         "why": "no Tier-1 handle in the corpus is this form"})
    # **An override belongs to the text its page names.** The store is the
    # workspace's, shared by every text, and each page is book-qualified
    # (`chukchi-materials-1-370`): a text's run reaches only its own, so it
    # judges only its own, or every other text's rows would read as dead.
    from .layout import stem as text_stem
    own = text_stem(root)
    for key in language_overrides(root):
        if key[0].rsplit("-", 2)[0] != own:
            continue
        if key not in used.overrides:
            page, line, form = key
            rows.append({"kind": "override", "key": f"{page} {line} {form}",
                         "cost": DEAD_COSTS["override"],
                         "why": "the form stands on no such line; lookup falls "
                                "through to the form table"})
    ruled_seams = seams(root)
    for ref in sorted(ruled_seams):
        if used.gaps.get(ref, ("", ""))[1] != "ruled":
            rows.append({"kind": "seam", "key": ref, "cost": DEAD_COSTS["seam"],
                         "why": "no generated page has a text page before it to "
                                "join; the ruling applies to nothing"})
    ruled_blocks = blocks(root)
    moved = []
    for key, b in ruled_blocks.items():
        ref, first, last = key
        if key not in used.blocks:
            rows.append({"kind": "block", "key": f"{ref} {first}…{last}",
                         "cost": DEAD_COSTS["block"],
                         "why": "no MainZone-Other band left unresolved runs from "
                                "this line to that one; the band asks again"})
        elif used.blocks[key] != b.seen:
            # **Moved is not dead.** The anchor still holds, so the generator
            # still applies the ruling; the band's text is not what it was ruled
            # on, which is the juncture for someone to look again.
            moved.append({"kind": "block", "key": f"{ref} {first}…{last}",
                          "ruled": b.kind, "status": b.status,
                          "seen": f"{b.seen} -> {used.blocks[key]}"})
    ruled_patches = patches(root)
    for key, p in ruled_patches.items():
        ref, first, last = key
        label = f"{ref} {first}…{last}"
        if key in used.refused:
            # **Refused is dead, not moved.** The anchor holds but the splice
            # would change what the page says, so the band is unresolved again.
            rows.append({"kind": "patch", "key": label, "cost": DEAD_COSTS["patch"],
                         "why": used.refused[key]})
        elif key not in used.patches:
            rows.append({"kind": "patch", "key": label, "cost": DEAD_COSTS["patch"],
                         "why": "a rulings/blocks.md row rules this band"
                                if key in ruled_blocks else
                                "no MainZone-Other band runs from this line to that "
                                "one; the band asks again"})
        elif used.patches[key] != p.seen:
            moved.append({"kind": "patch", "key": label, "ruled": p.source,
                          "status": p.status,
                          "seen": f"{p.seen} -> {used.patches[key]}"})
    ruled_errata = errata(root)
    for key in ruled_errata:
        ref, line, printed = key
        if key not in used.errata:
            # **A dead erratum does not ask again**: the misprint reads as
            # printed, unmarked, and nothing on the page says a correction was lost.
            rows.append({"kind": "erratum", "key": f"{ref} {line} {printed}",
                         "cost": DEAD_COSTS["erratum"],
                         "why": used.errata_refused.get(
                             key, "the line does not print this string")})
    ruled_occurrences = occurrences(root)
    for key in ruled_occurrences:
        if key not in used.occurrences:
            ref, line, form = key
            rows.append({"kind": "occurrence", "key": f"{ref} {line} {form}",
                         "cost": DEAD_COSTS["occurrence"],
                         "why": used.occurrences_refused.get(
                             key, "no unlinked hit of this form starts on this line")})
    ruled_transpositions = transpositions(root)
    for key in ruled_transpositions:
        if key not in used.transpositions:
            # Error, for an erratum's reason: the lines read as printed, and
            # nothing on the page says a reading order was lost.
            ref, first, second = key
            rows.append({"kind": "transposition", "key": f"{ref} {first} {second}",
                         "cost": DEAD_COSTS["transposition"],
                         "why": used.transpositions_refused.get(
                             key, "the page does not set these two lines")})
    counts = {"hyphen": len(_hyphen_table(root)), "note": len(note_runovers(root)),
              "form": len(languages(root)), "override": sum(1 for k in language_overrides(root)
                                                       if k[0].rsplit("-", 2)[0] == own),
              "block": len(ruled_blocks), "seam": len(ruled_seams),
              "patch": len(ruled_patches), "erratum": len(ruled_errata),
              "occurrence": len(ruled_occurrences),
              "transposition": len(ruled_transpositions)}
    summary = {k: f"{n - sum(1 for r in rows if r['kind'] == k)}/{n} live"
               for k, n in counts.items()}
    return {"summary": summary, "dead": rows, "moved": moved, "unbuilt": unbuilt,
            "ok": not any(r["cost"] == "error" for r in rows)}
