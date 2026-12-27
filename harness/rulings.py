"""The editor's rulings over the generator — each question a page raises that no
rule can decide, answered once, in a text's `rulings/`.

Not `config/`, which tunes a pass, nor `gt/`, which is human-checked: a ruling is a
judgement about the book, at the rank of whoever made it, and may be a model's. The
generator reads every one on each run, so a regenerated page carries it
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass").

Each kind is one markdown table, keyed by what it judges:

- `hyphens.md` — `| token | ruling | note |`, ruling `close` or `keep`: a line-end
  hyphen neither the corpus nor the scan can decide. The ruling is about the *word*,
  case ignored, and holds wherever it breaks. `join` is a word broken at a line end
  with no hyphen printed; the row spells it whole.
- `notes.md` — `| ref | line | ruling | note |`, ruling `continues`: foot-text running
  over from the previous page, keyed by its first line's ALTO `@ID`, which `gt/ocr/`
  never renumbers.
- `blocks.md` — `| ref | first | last | kind | status | by | seen | note |`: what a
  `MainZone-Other` band is (`BLOCK_KINDS`), keyed by its first and last line `@ID`.
  `status` is its rank, `#llm` or `#gt` on the page; `by` says who proposed it; `seen`
  hashes what the band held when it was ruled (`band_seen`).

**An anchor that does not resolve applies to nothing**, and the question it answered
comes back on the page (`DEAD_COSTS` has the exceptions).

Malformed tables raise rather than skip a row: a ruling silently dropped reads like a
question nobody answered.

**Four tables are the rulings database's copy** (`harness/rulings_db.py`, which writes them
and nothing else does): `language.md`, a form's language wherever this book prints it;
`language_here.md`, on one line; `dictionary.md`, what a form means; `compound.md`, a
compound set half in English. A form of several words is a phrase (`phrases`). The rank the
TEI carries follows `status`; a model's row stands at `#llm` with no review coming
(`docs/decisions.md`, "A model's language ruling stands"). `lang` is one of:

- a `langs.py` code — the form is a word of that language;
- **several codes, space-separated** (`ckt kpy`) — the book gives it as a word of each,
  as it does `taˊn˙ñɪtan`. `xml:lang` holds one tag, so the page says `mul` and this
  store says which;
- **`und`** — the contexts were read and the book does not settle it. No row at all
  means nobody has looked;
- **`mul`** — translingual: used across the region's languages and owned by none, as the
  dog-driving calls are. The page says `mul` here too;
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
from .refs import norm_ref

#: A text's rulings directory, beside `gt/` and `config/`; the workspace's holds the
#: database and its rounds.
DIR = "rulings"
HYPHENS = "hyphens.md"
NOTES = "notes.md"
HYPHEN_RULINGS = ("close", "keep")
NOTE_RULINGS = ("continues",)

#: The ruling that a detected form is not foreign: the generator sets it as text.
NOT_FOREIGN = "none"
#: BCP-47's undetermined and multiple-languages codes. `mul` in a ruling is a
#: translingual form; on the page it also stands for a ruling of several codes.
UNDETERMINED, SEVERAL = "und", "mul"
LANG_STATUSES = ("proposed", "ratified")
#: The rank a ruling carries in the TEI. `validate` re-derives a `#gt` from this store
#: on every run.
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
    """The casefolded words `rulings/hyphens.md` rules `join`: broken at a line end
    **with no hyphen at all**, `ђоон` / `каlе́` (1-370). `detectors.joined_words`
    rejoins each as the row spells it, its own hyphen and all."""
    return frozenset(k for k, r in _hyphen_table(root).items() if r == "join")


def note_runovers(root: Path = Path(".")) -> set[tuple[str, str]]:
    """`{(ref, line @ID)}` for every note ruled foot-text running over from the
    previous page, from `rulings/notes.md`. Match both halves: an `@ID` alone names
    no page."""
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


#: The source's own errors, corrected. **Not a misread**, which is a `gt/ocr/`
#: correction; `gt/` keeps what the page prints. The misprint stays in `<sic>`, the
#: correction beside it in `<corr>` at the row's rank.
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

    Keyed by the line and the printed string, so re-cutting a band moves nothing, and
    a line corrected in `gt/ocr/` until it does not print the string leaves the row
    dead, which `tei rulings` reports. The printed string must stand once on its line:
    twice, and the row could mean either."""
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
#: `gt/ocr/` and the page both keep the print's order, each line in a `<seg>`, and a
#: `<listTranspose>` says the text reads the second first; the reading view sets them
#: so, with a lettered note giving the print's order.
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

    `first` is the line the print sets above, `second` the one below it, and the text
    reads `second` then `first`. They must be consecutive lines of one block, which
    the generator checks; a row whose lines are not is dead, and `tei rulings` says
    so."""
    path = Path(root) / DIR / TRANSPOSITIONS
    return _transpositions_table(
        path.read_text(encoding="utf-8") if path.exists() else "", path.name)


def _transpositions_table(text: str, name: str
                          ) -> dict[tuple[str, str, str], Transposition]:
    """`transpositions`' rows, parsed out of the table's text, so a writer can check a
    table before anything is on disk."""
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
#: or the form stands inside a longer native name. Keyed by the page, the line's
#: `@ID` and the form as the page sets it. `entity` is the entry it means
#: (`class:slug`), or `none`: not a mention of anything the store holds (the verb
#: *to bear*, *Mäˊᵋmi* inside *Mäˊᵋmi-piˊlhɪn*).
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
#: What a `MainZone-Other` band may be ruled: the shapes a rule can write without
#: reading the page. `attribution` is the informant line a text is told by (`Told by
#: Qoˊtêrg̣ɪn (man) …`). `paraphrase` is another author's matter in Bogoras's words, set
#: in the extracts' small type and cited by a note (`2-054`, Jochelson) — a
#: `<quote type="indirect">`, so it is never read as the source's own words. `title`
#: is the work's own title where its text begins (`1-021`'s `THE CHUKCHEE.`), which
#: outranks every heading in it and is none of the ToC's. A table, a gloss list or
#: verse is a reading of the scan, so a structure patch (`PATCHES` below).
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

    Not the anchor, which is the first and last `@ID` and decides whether a ruling
    applies. This decides whether someone looks again: a ruling whose band has moved
    still applies, and `tei rulings` lists it as moved."""
    import hashlib
    h = hashlib.sha256()
    for line_id, text in lines:
        h.update(f"{line_id}\0{unicodedata.normalize('NFD', text)}\n".encode())
    return h.hexdigest()[:10]


def blocks(root: Path = Path(".")) -> dict[tuple[str, str, str], BlockRuling]:
    """`{(ref, first line @ID, last line @ID): BlockRuling}` from
    `rulings/blocks.md` — `| ref | first | last | kind | status | by | seen | note |`.

    Keyed by the band's two end lines, which `gt/ocr/` never renumbers: re-cut the band
    and the ruling applies to nothing, and the band asks again. A zone's own id is
    re-minted on every save and is no anchor. `ed` is a human's act and so is never
    `proposed`.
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
#: one TEI file each, named by the band's first line `@ID`. Tracked, unlike the pages
#: beside them in `tei/`.
PATCHES = "tei/patches"
TEI_NS = "http://www.tei-c.org/ns/1.0"
#: What a patch may set at its top. At least one must be structure: a band that is only
#: a paragraph, a quotation or a heading is a `blocks.md` row. `closer` is what a preface
#: closes with, its `signed` name and `dateline` (`1-016`); it must end the page's body.
PATCH_STRUCTURE = ("table", "list", "lg", "sp", "closer")
PATCH_TOP = (*PATCH_STRUCTURE, "p", "quote")
#: Every element a patch may hold. **None of the generator's own** (`<foreign>`, `<rs>`,
#: `<ref>`, `<note>`, `<lb>`), which it writes into the patch's cells itself. A patch
#: says where the text breaks, never what it says.
PATCH_ELEMENTS = frozenset((*PATCH_TOP, "row", "cell", "head", "item", "label",
                            "l", "speaker", "trailer", "seg", "signed",
                            "dateline"))
#: `xml:id`, in Clark notation, as lxml keys it.
PATCH_XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
#: Attributes a patch may write. No `@resp` or `@source`, which the generator writes from
#: the patch's `status` and file; no `@xml:lang`, which is `rulings/language.md`'s. An id
#: and a pointer at it stand on a `<seg>` only: an interlinear gloss is a
#: `<seg corresp="#w4">` under the source word `<seg xml:id="w4">`. The id is local to
#: the patch; the generator makes it the page's (`ids`' scheme).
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
    optional `note` — and holding the TEI the band is. Anchored as a block ruling is,
    by the band's end lines. Whether the patch's text is the band's is not checked
    here but in `patch.splice`, on every run."""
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
    """Raise unless a patch's ids and pointers close over the patch: every id a plain
    local name, used once and pointed at; every `@corresp` naming one of them."""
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


def _stored(root: Path, table: str) -> list[tuple[str, dict[str, str]]]:
    """One of the database's files as `(where, row)`, each row a dict by column."""
    from .rulings_db import TABLES, columns
    path, cols = Path(root) / DIR / f"{table}.md", columns(table)
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    head = next((ln for ln in text.splitlines() if ln.startswith("|")), "")
    if head and tuple(c.strip() for c in head.strip("|").split("|")) != cols:
        raise Malformed(f"{path.name}: header {head!r}, not {' | '.join(cols)}")
    out, seen, width = [], set(), len(TABLES[table].key)
    for no, cells in _table_rows(text, path.name, len(cols)):
        where, key = f"{path.name}:{no}", tuple(cells[:width])
        if key in seen:
            raise Malformed(f"{where}: {' '.join(key)!r} is ruled twice")
        seen.add(key)
        row = dict(zip(cols, cells, strict=True))
        if row["status"] not in LANG_STATUSES:
            raise Malformed(f"{where}: status {row['status']!r} — one of "
                            f"{', '.join(LANG_STATUSES)}")
        out.append((where, row))
    return out


def _lang_row(where: str, form: str, lang: str) -> str:
    """Check one row; return its `lang` with the codes single-spaced.

    One code, or several, each a language and none repeated. `und`, `none` and `mul`
    stand alone; `mul` in a row is *translingual* (the dog-driving calls, 1-147)."""
    codes = lang.split()
    alone = len(codes) == 1 and (codes[0] == NOT_FOREIGN or codes[0] in LANGS)
    several = len(codes) > 1 and len(set(codes)) == len(codes) and all(
        c in LANGS and c not in (UNDETERMINED, SEVERAL) for c in codes)
    if form != " ".join(form.split()):
        raise Malformed(f"{where}: {form!r} — a phrase's words, one space "
                        "between each")
    if not form or not (alone or several):
        raise Malformed(
            f"{where}: {form!r} {lang!r} — a form; and a langs.py code, several "
            f"space-separated, {UNDETERMINED!r} or {NOT_FOREIGN!r}")
    return " ".join(codes)


def tei_lang(lang: str) -> str:
    """What a ruling's `lang` is on the page: the code, or `mul` for several."""
    return SEVERAL if len(lang.split()) > 1 else lang


class Meaning(NamedTuple):
    """What a form means, a row of `dictionary.md`. `word` names the form this one is a
    spelling of (`Kukuˊlpɪn` for `Kukuˊlpin`), whose own `word` is blank. `gloss` is the
    page's words for it, copied as printed: one piece bare (`rich in reindeer`), several
    with the page's marks round each (`“people,” “folk”`). `description` says what the form
    is, in the row-writer's words. **All `#llm`, whatever the language's row carries.**"""

    form: str
    word: str
    gloss: str
    description: str


def dictionary(root: Path = Path(".")) -> dict[str, Meaning]:
    """`{form: Meaning}` from `dictionary.md`."""
    return {r["form"]: Meaning(r["form"], r["word"], r["gloss"], r["description"])
            for _, r in _stored(root, "dictionary")}


def headword(rows: dict[str, Meaning], form: str) -> str:
    """The word a spelling belongs to: its row's `word`, or itself."""
    r = rows.get(form)
    return r.word if r is not None and r.word else form


def meaning(rows: dict[str, Meaning], form: str) -> Meaning | None:
    """The row whose cells say what `form` means: its own, what the page printed for this
    spelling, else its word's; None where neither says anything."""
    r = rows.get(form)
    for c in (r, rows.get(r.word) if r and r.word else None):
        if c is not None and (c.gloss or c.description):
            return c
    return None


def gloss_line(row: Meaning) -> str:
    """What a form means, in one line, for a reader: the book's words in curly
    quotes, then the description. Both are `#llm`; the line is a reading."""
    return " — ".join(p for p in (f"“{row.gloss}”" if row.gloss else "",
                                  row.description) if p)


def languages(root: Path = Path(".")) -> dict[str, tuple[str, str]]:
    """`{form: (lang, status)}` from `language.md`.

    The form is the lexicon's identity — the exact surface form, NFD, case kept —
    so `Keˊlet` and `keˊlet` are two rulings, as they are two cards."""
    return {r["form"]: (_lang_row(where, r["form"], r["lang"]), r["status"])
            for where, r in _stored(root, "language")}


def languages_here(root: Path = Path(".")) -> dict[tuple[str, str], tuple[str, str]]:
    """`{(line @ID, form): (lang, status)}` from `language_here.md`: a form ruled on one
    line apart from its own row. An `@ID` says its page and is the book's only one."""
    return {(r["line"], r["form"]): (_lang_row(where, r["form"], r["lang"]), r["status"])
            for where, r in _stored(root, "language_here")}


def is_phrase(form: str) -> bool:
    """A form of several words, `Qoˊrên vaˊɪrg̣ɪn`: a row about the run of them."""
    return len(form.split()) > 1


def phrases(root: Path = Path(".")) -> dict[str, tuple[str, str]]:
    """`{phrase: (lang, status)}`, the rows of `language.md` whose form is several
    words. No token is one, so none rules a word's language; `generate` sets the
    phrase round the words wherever the page prints them in that order, and its
    gloss is the phrase's, not any word's."""
    return {f: v for f, v in languages(root).items() if is_phrase(f)}


#: **A compound the print sets half in English**, `keˊlᴇ-husband`, `Dog-kavraˊlɪt`. A
#: row names the non-native part, a prefix or a suffix joined by a hyphen; `tier1_terms`
#: cuts the handle to the rest, so the language, the lexicon and the page all see
#: `keˊlᴇ`. Which half is English is a reading, never a lexicon hit: `lɪˊê-ran`'s `ran`
#: and `Ot-ᴇnmɪtaˊhɪn`'s `Ot` are English words and here Chukchi. A row whose non-native
#: part is `none` records that, so `compound_candidates` does not ask again.


def native_part(form: str, other: str) -> str:
    """What is left of a printed compound without its non-native part."""
    if other == NOT_FOREIGN:
        return form                        # read, and wholly native: `lɪˊê-ran`
    if other and form.startswith(f"{other}-"):
        native = form[len(other) + 1:]
    elif other and form.endswith(f"-{other}"):
        native = form[:-len(other) - 1]
    else:
        raise Malformed(f"{other!r} is not a hyphen-joined prefix or suffix of {form!r}")
    if not native:
        raise Malformed(f"nothing native would be left of {form!r}")
    return native


def compounds(root: Path = Path(".")) -> dict[str, str]:
    """`{printed compound: native form}` from `compound.md`, at either status: the row
    moves no rank, only where the handle ends."""
    out: dict[str, str] = {}
    for where, r in _stored(root, "compound"):
        try:
            out[r["form"]] = native_part(r["form"], r["part"])
        except Malformed as e:
            raise Malformed(f"{where}: {e}") from e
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

    By form, so the reader sees every context at once, which is also how a form set in
    two languages shows itself. `text` is the line with its neighbours; `line` is the
    ALTO `@ID` a `language_here` row is keyed by. A form ruled, ruled at that place, or
    given a single language by its ratified aliases is not pending. **Asked of the
    database** (`rulings_db.standing`): the files wait for the round to end.
    """
    from .entities import alias_index, alias_langs, load
    from .rulings_db import standing

    forms = {r["form"] for r in standing(root, "language")}
    here = {(r["line"], r["form"]) for r in standing(root, "language_here")}
    aliases = alias_langs(alias_index(load(root)))
    return _occurrences(
        root, refs, lambda form, _page, lid: not (
            (lid, form) in here or form in forms or form in aliases),
        near=1, tick=tick)


def gloss_pending(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The meanings nobody has given: every form with a language ruling that stands on
    `refs` and that neither its own dictionary row nor its word's says anything of, with
    every place it stands, as `language_pending` gives them, and its ruling's `lang`,
    `status` and `note`. Two lines either side rather than one: a gloss is often the
    sentence before the form.

    **Only a form whose ruling names a Tier-1 language is asked about**: the book
    glosses no `rôle` (`none`), nor `Hälfte` in a German title.

    **By word, not by spelling.** A spelling's occurrences join its word's, each saying
    which `spelling` it is, so the word is glossed once. The word is listed even where
    only a spelling of it stands on these pages."""
    from .langs import is_tier1
    from .rulings_db import standing
    rows = {r["form"]: r for r in standing(root, "language")
            if any(is_tier1(c) for c in r["lang"].split())}
    here = {(r["line"], r["form"]): r for r in standing(root, "language_here")
            if any(is_tier1(c) for c in r["lang"].split())}
    said = {r["form"]: Meaning(r["form"], r["word"], r["gloss"], r["description"])
            for r in standing(root, "dictionary")}

    def wanted(form, _p, lid):
        return (form in rows or (lid, form) in here) and meaning(said, form) is None

    from .generate import phrase_matcher
    matcher = phrase_matcher({f: (r["lang"], r["status"]) for f, r in rows.items()
                              if is_phrase(f) and meaning(said, f) is None})
    out: dict[str, dict] = {}
    for f in _occurrences(root, refs, wanted, near=2, tick=tick, phrases=matcher):
        head = headword(said, f["form"])
        r = rows.get(head) or rows.get(f["form"]) or here[
            next((o["line"], f["form"]) for o in f["occurrences"])]
        w = out.setdefault(head, {"form": head, "spellings": [], "occurrences": [],
                                  "lang": r["lang"], "status": r["status"],
                                  "note": r["note"]})
        w["spellings"].append(f["form"])
        w["occurrences"] += [{**o, "spelling": f["form"]} for o in f["occurrences"]]
    for w in out.values():
        w["count"] = len(w["occurrences"])
    return list(out.values())


#: How alike two reductions must be for one to be shown beside the other, and how many are.
ALIKE, ALIKE_SHOWN = 0.8, 4


def alike(root: Path, forms: list[str]) -> dict[str, list[dict]]:
    """`{form: its likest dictionary words}`, for a reader to say whether a form is one of
    them spelt another way (`Teˊpän`, `Teˊpqän`). A question, never a link: the likeness is
    of letters, their marks and case dropped (`marks.reduction`)."""
    from difflib import SequenceMatcher

    from .marks import handle_table, reduction
    from .rulings_db import standing
    table = handle_table(root)
    said = {r["form"]: r for r in standing(root, "dictionary")}
    known = [(reduction(f, table), f) for f in said if not is_phrase(f)]
    out: dict[str, list[dict]] = {}
    for form in forms:
        if is_phrase(form):
            continue
        sm = SequenceMatcher(autojunk=False)
        sm.set_seq2(reduction(form, table))
        best: dict[str, float] = {}
        for red, f in known:
            sm.set_seq1(red)
            if (f != form and sm.real_quick_ratio() >= ALIKE
                    and sm.quick_ratio() >= ALIKE and (n := sm.ratio()) >= ALIKE):
                head = said[f]["word"] or f
                if head != form:
                    best[head] = max(n, best.get(head, 0))
        if best:
            top = sorted(best, key=lambda f: (-best[f], f))[:ALIKE_SHOWN]
            out[form] = [{"form": f, "gloss": said[f]["gloss"],
                          "description": said[f]["description"]} for f in top]
    return out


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


#: A quoted basis in a note: straight double quotes.
_QUOTE = re.compile(r'"([^"]+)"')
#: Where a reader elides inside a quote; each piece must be the book's.
_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…)\s*")


def _book_text(root: Path) -> tuple[str, str, str]:
    """`gt/ocr/`, every page, as one string three times: lines joined by a
    space; with a line-end hyphen closed; and with it kept and the space dropped
    (`entrance-` / `room`) — so a quote is found whichever way the reader rejoined a
    broken word. Normalized by `_norm`, casefolding included: a quote begun
    mid-sentence with its first word's case changed is not a misquotation."""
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
#: space the book text joins lines with.
_LINE_MARK = re.compile(r"\s+/\s+")


def _norm(s: str) -> str:
    return " ".join(_LINE_MARK.sub(" ", unicodedata.normalize("NFD", s)).casefold().split())


def quotes(note: str) -> list[str]:
    """The straight-quoted spans of a note, normalized as the book text is."""
    return [_norm(q) for q in _QUOTE.findall(note)]


def unprinted(gloss: str, book: tuple[str, ...]) -> bool:
    """True when a form row's gloss is not, word for word, in `gt/ocr/`.

    A floor like `unquoted`: the book printing these words says nothing about whether
    they gloss this form. Pieces the page gives apart are joined by `…`, and each must
    be the book's on its own. A gloss carrying `pending`'s ` / ` line marker is
    refused, where a note's quote may keep it: the gloss is shown to a reader."""
    if _LINE_MARK.search(gloss):
        return True
    pieces = [_norm(p) for p in _ELLIPSIS.split(gloss) if p.strip()]
    return any(not any(p in b for b in book) for p in pieces)


def unquoted(note: str, form: str, book: tuple[str, ...]) -> bool:
    """True when the note quotes nothing the book prints: no straight-quoted span
    whose every piece (between ellipses) stands in `gt/ocr/`, of three words or
    more — or two, where the span holds the form itself, `"(Eskimo, Iqaˊluwhak)"`.

    A floor that proves nothing: it stops rows written by script with one stock note,
    but a common phrase pasted into every row passes, which is what `shared_quotes`
    counts for the coordinator."""
    f = _norm(form)
    for q in _QUOTE.findall(note):
        pieces = [_norm(p) for p in _ELLIPSIS.split(q) if p.strip()]
        words = sum(len(p.split()) for p in pieces)
        if (words >= 3 or (words >= 2 and any(f in p for p in pieces))) and all(
                any(p in b for b in book) for p in pieces):
            return False
    return True


def shared_quotes(rows: list[dict], over: int = 3) -> list[dict]:
    """Every quote more than `over` of these language rows carry, most first.

    A quote many rows share is either a list's heading, which is right, or a
    stock phrase pasted down a file, the failure `unquoted` cannot see. **The
    coordinator's to read, never the reader's**: a reader shown it takes it for a fault
    and cuts the heading out of the rows it decided."""
    seen: dict[str, int] = {}
    for r in rows:
        for q in set(quotes(r["note"])):
            seen[q] = seen.get(q, 0) + 1
    return [{"quote": q, "rows": n}
            for q, n in sorted(seen.items(), key=lambda kv: -kv[1]) if n > over]


# --- the coordinator's nets ----------------------------------------------------
#
# A reader may never decide from a form's spelling, or from a people merely named
# near it. These look at both, after the reader, to put a `ckt` ruling in front of a
# human where either disagrees. A flag is a question; nothing here changes a row.


#: A sort carried by at most this many forms ruled Chukchee is rare in Chukchee.
RARE_IN_CKT = 2


def key_sorts(root: Path = Path(".")) -> list[str]:
    """The sorts of the p. 10 key, NFD, from `edition/alphabet.json`. The spirant
    series (`b'`, `p'` …) is left out: no instance is confirmed corpus-wide, and a
    bare `'` is an English apostrophe as often as a sort.

    Never read a sort a key leaves out as absent from the language: the *Mythology* key
    glosses no plain `g`, which is attested in Chukchee. `sort_census` counts use."""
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
                  # `Even`, from "Lamut (Even)", is also an English word opening a
                  # sentence; the book says Lamut.
                  if w not in ("Southern", "Chukchi", "Chukchee", "Even")}
    return re.compile(r"\b(" + "|".join(sorted(words)) + r")\w*")


def audit(root: Path, rows: list[dict]) -> dict:
    """The coordinator's nets over a round's language rows, for a human to read:

    - `rare_sorts` — a `ckt` ruling on a form holding a sort that at most
      `RARE_IN_CKT` forms ruled Chukchee carry, and other languages carry more, by
      `sort_census` over every ruling of the book. The census is the readers' own
      rulings, so it can single out an outlier (a dropped mark, `naˊrgɪn` for
      `naˊrg̣ɪn`) and cannot prove a pattern;
    - `beside_another_people` — a `ckt` ruling where a context line names another
      people or language (often right: Bogoras gives the neighbour's form beside
      the Chukchee one);
    - `shared_quotes` — a quote more than three rows carry.
    """
    from .paths import all_refs
    from .rulings_db import standing
    sorts, peoples = key_sorts(root), _peoples()
    ruled: dict[str, set[str]] = {}
    for r in [*standing(root, "language"), *standing(root, "language_here")]:
        ruled.setdefault(r["form"], set()).update(r["lang"].split())
    census = sort_census(ruled, sorts)
    ckt = {r["form"] for r in rows if "ckt" in r["lang"].split()}
    by_sort = []
    for f in sorted(ckt):
        rare = [f"{s} ({census[s]['ckt']} ckt, {census[s]['other']} other)"
                for s in sorts_in(f, sorts)
                if census[s]["ckt"] <= RARE_IN_CKT and census[s]["other"] > census[s]["ckt"]]
        if rare:
            by_sort.append({"form": f, "sorts": "; ".join(rare)})
    near = []
    for f in _occurrences(root, all_refs(root, "gt/ocr"), lambda form, _p, _l: form in ckt,
                          near=1) if ckt else []:
        named = sorted({m.group(1) for o in f["occurrences"]
                        for m in peoples.finditer(o["text"])})
        if named:
            near.append({"form": f["form"], "names": " ".join(named),
                         "contexts": f["count"]})
    return {"rare_sorts": by_sort, "beside_another_people": near,
            "shared_quotes": shared_quotes(rows)}


# ------------------------------------------------------------- what still applies

@dataclass
class Consulted:
    """The ruling keys a generator run consulted — the collector `generate.build`
    fills when handed one. **The generator is the only witness of "applies"**: never
    derive it a second time here, where it could disagree with the page."""

    hyphens: set[str] = field(default_factory=set)
    notes: set[tuple[str, str]] = field(default_factory=set)
    forms: set[str] = field(default_factory=set)
    here: set[tuple[str, str]] = field(default_factory=set)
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


#: What a dead row costs, by kind. `report` where its question comes back on its own.
#: `error` where nothing asks again: a dead `language_here` row falls through to the form's own,
#: the answer it was written to correct, and a dead erratum or transposition leaves the
#: text reading as printed, unmarked.
DEAD_COSTS = {"hyphen": "report", "note": "report", "language": "report",
              "language_here": "error", "block": "report",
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
    false where either side is a band the witnesses do not read. Settled gaps are
    included: this exists to show a `fresh` by the label alone, where the label is that
    of a band further down."""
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

    Builds each page in memory and lists every row the generator never reached. `refs`
    should be every generatable page: a ruling consulted only on a page left out reads
    as dead. Writes nothing.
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
            rows.append({"kind": "language", "key": form, "cost": DEAD_COSTS["language"],
                         "why": "no Tier-1 handle in the corpus is this form"})
    for line, form in languages_here(root):
        if (line, form) not in used.here:
            rows.append({"kind": "language_here", "key": f"{line} {form}",
                         "cost": DEAD_COSTS["language_here"],
                         "why": "the form stands on no such line; lookup falls "
                                "through to its row in language.md"})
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
            # Moved is not dead: the generator still applies the ruling, but the
            # band's text is not what it was ruled on (`band_seen`).
            moved.append({"kind": "block", "key": f"{ref} {first}…{last}",
                          "ruled": b.kind, "status": b.status,
                          "seen": f"{b.seen} -> {used.blocks[key]}"})
    ruled_patches = patches(root)
    for key, p in ruled_patches.items():
        ref, first, last = key
        label = f"{ref} {first}…{last}"
        if key in used.refused:
            # Refused is dead, not moved: the anchor holds but the splice would
            # change what the page says, so the band is unresolved again.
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
            ref, first, second = key
            rows.append({"kind": "transposition", "key": f"{ref} {first} {second}",
                         "cost": DEAD_COSTS["transposition"],
                         "why": used.transpositions_refused.get(
                             key, "the page does not set these two lines")})
    counts = {"hyphen": len(_hyphen_table(root)), "note": len(note_runovers(root)),
              "language": len(languages(root)),
              "language_here": len(languages_here(root)),
              "block": len(ruled_blocks), "seam": len(ruled_seams),
              "patch": len(ruled_patches), "erratum": len(ruled_errata),
              "occurrence": len(ruled_occurrences),
              "transposition": len(ruled_transpositions)}
    summary = {k: f"{n - sum(1 for r in rows if r['kind'] == k)}/{n} live"
               for k, n in counts.items()}
    return {"summary": summary, "dead": rows, "moved": moved, "unbuilt": unbuilt,
            "ok": not any(r["cost"] == "error" for r in rows)}
