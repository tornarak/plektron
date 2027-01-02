"""The editor's rulings over the generator — each question a page raises that no
rule can decide, answered once, in a text's `rulings/`.

Not `config/`, which tunes a pass, nor `gt/`, which is human-checked: a ruling is a
judgement about the book, at the rank of whoever made it, and may be a model's. The
generator reads every one on each run, so a regenerated page carries it
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass").

Each kind is one table of the rulings database (`harness/rulings_db.py`), whose `TABLES`
has its columns and what its rows say. `rulings/language` is the table `language`.

**An anchor that does not resolve applies to nothing**, and the question it answered
comes back on the page (`DEAD_COSTS` has the exceptions).

Malformed tables raise rather than skip a row: a ruling silently dropped reads like a
question nobody answered.

A form of several words is a phrase (`phrases`). The rank the TEI carries follows `review`,
which only the editor's yes raises;
a model's row stands at `#llm` with no review coming (`docs/decisions.md`, "A model's
language ruling stands"). A language ruling's `lang` is one of:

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
from collections.abc import Callable, Sequence, Set
from dataclasses import dataclass, field
from functools import cache, wraps
from itertools import pairwise
from pathlib import Path
from statistics import median
from typing import NamedTuple

from .langs import LANGS
from .picture_names import ALT, image_value
from .reference_patterns import Patterns, compiled, incomplete, why_not
from .refs import NTH, norm_ref, ref_of_line
from .tags import tidy

#: The workspace's directory the database is in.
DIR = "rulings"
HYPHEN_RULINGS = ("close", "keep")

#: The ruling that a detected form is not foreign: the generator sets it as text.
NOT_FOREIGN = "none"
#: BCP-47's undetermined and multiple-languages codes. `mul` in a ruling is a
#: translingual form; on the page it also stands for a ruling of several codes.
UNDETERMINED, SEVERAL = "und", "mul"
LANG_STATUSES = ("proposed", "ratified")
#: The rank a ruling carries in the TEI. `validate` re-derives a `#gt` from this store
#: on every run.
LANG_RANK = {"proposed": "#llm", "ratified": "#gt"}


#: What `review` says of a row only the checks every row must pass have looked at.
UNREAD = "mz"


def status_of(row: dict) -> str:
    """Whether the editor has said yes to a row, which alone raises its rank on the page."""
    return "ratified" if row["review"] == "ed" else "proposed"


class Malformed(ValueError):
    """A ruling table the loader will not guess about."""


def _hyphen_table(root: Path) -> dict[str, str]:
    return {r["word"].lower(): r["ruling"]           # as `detectors._fold` keys it
            for r in stored(root, "hyphen")}


def hyphens(root: Path = Path(".")) -> dict[str, bool]:
    """`{casefolded word: close?}` from `rulings/hyphen`: its `close` and
    `keep` rows, a hyphen the line end holds that neither the corpus nor the scan can
    decide. The ruling is about the word and holds wherever it breaks."""
    return {k: r == "close" for k, r in _hyphen_table(root).items() if r != "join"}


def hyphen_joins(root: Path = Path(".")) -> frozenset[str]:
    """The casefolded words `rulings/hyphen` rules `join`: broken at a line end
    **with no hyphen at all**, `ђоон` / `каlе́` (1-370). `detectors.joined_words`
    rejoins each as the row spells it, its own hyphen and all."""
    return frozenset(k for k, r in _hyphen_table(root).items() if r == "join")


def note_runovers(root: Path = Path(".")) -> set[tuple[str, str]]:
    """`{(ref, line @ID)}` for every note ruled foot-text running over from the
    previous page, by its first line, from `rulings/note_runover`."""
    return {(ref_of_line(r["line"]), r["line"]) for r in stored(root, "note_runover")}


def reference_patterns(root: Path = Path(".")) -> Patterns:
    """How this book prints a reference, from `rulings/reference_pattern`. Whoever made a row,
    what it finds is a rule's and carries `#mz`."""
    rows = stored(root, "reference_pattern")
    if why := incomplete((r["kind"], r["name"]) for r in rows):
        raise Malformed(f"reference_pattern: {why}")
    return compiled(tuple((r["kind"], r["name"], r["pattern"]) for r in rows))


#: `continues`: an element and its unit run across; `resumes`: the element runs
#: across and the page opens a new unit of it — a list at its next item, a
#: quotation at a new paragraph; `fresh`: nothing runs across.
SEAM_RULINGS = ("continues", "resumes", "fresh")


def seams(root: Path = Path(".")) -> dict[str, tuple[str, str, str]]:
    """`{ref: (ruling, by, note)}` from `rulings/page_join`, keyed by the page *after*
    the gap. A ruling settles a gap the two witnesses do not — the measured indent
    (`data/opens.json`) and the zone label — and so must say why (`note`)."""
    return {r["page"]: (r["ruling"], r["by"], r["note"])
            for r in stored(root, "page_join")}


#: The source's own errors, corrected. **Not a misread**, which is a `gt/ocr/`
#: correction; `gt/` keeps what the page prints. The misprint stays in `<sic>`, the
#: correction beside it in `<corr>` at the row's rank.


@dataclass(frozen=True)
class Erratum:
    corrected: str
    status: str
    by: str
    note: str
    #: `corrected` without the prose ending its text marks off (`marks.stem`).
    word: str

    @property
    def rank(self) -> str:
        return LANG_RANK[self.status]


def corrects_native(e: Erratum, printed: str, native: str) -> bool:
    """May this erratum correct the native word `native`? Only the editor's own, one whole
    word for one whole word (the editor, 2026-12-27): a model's correction would put
    letters in the edition that nobody has read off a page. What the sentence hangs on the
    word, `’а` or `’s`, may stand in the row, the same on both sides."""
    ending = printed.removeprefix(native)
    return (e.status == "ratified" and len(e.corrected.split()) == 1
            and (printed == native or (printed == native + ending and ending[0] == "’"
                                       and e.corrected == e.word + ending)))


def joins_native(e: Erratum, printed: str) -> bool:
    """Is this erratum the editor's own, one word the print sets with a space in it put together,
    every letter as printed (`Eˊrmeč ɪn`, `Eˊrmečɪn`)? Nothing is read that is not on the page."""
    return (e.status == "ratified" and len(printed.split()) > 1
            and e.corrected == "".join(printed.split()))


def keeps_native(e: Erratum, forms: Sequence[str]) -> list[int] | None:
    """Where each of these native words stands in the correction, in their order, if it leaves
    them all as printed and is the editor's own: it sets right the bracket, the quotation mark
    or the English beside them. None where it changes one or drops it."""
    if e.status != "ratified" or not forms:
        return None
    out, at = [], 0
    for form in forms:
        while True:
            at = e.corrected.find(form, at)
            if at < 0:
                return None
            end = at + len(form)
            if not any(c == "-" or unicodedata.category(c)[0] in "LMN"
                       or unicodedata.category(c) == "Sk"
                       for c in (e.corrected[at - 1:at], e.corrected[end:end + 1]) if c):
                break
            at += 1
        out.append(at)
        at = end
    return out


def errata(root: Path = Path(".")) -> dict[tuple[str, str, str], Erratum]:
    """`{(ref, line @ID, printed): Erratum}` from `rulings/misprint`.

    Keyed by the line and the printed string, so re-cutting a band moves nothing, and
    a line corrected in `gt/ocr/` until it does not print the string leaves the row
    dead, which `ruling check` reports. The printed string must stand once on its line:
    twice, and the row could mean either."""
    from .marks import stemmer
    cut = stemmer(root)
    return {(ref_of_line(r["line"]), r["line"], r["printed"]):
            Erratum(r["corrected"], status_of(r), r["by"], r["note"], cut(r["corrected"]))
            for r in stored(root, "misprint")}


#: Two printed lines the compositor set the wrong way round. **Not a misread**:
#: `gt/ocr/` and the page both keep the print's order, each line in a `<seg>`, and a
#: `<listTranspose>` says the text reads the second first; the reading view sets them
#: so, with a lettered note giving the print's order.


@dataclass(frozen=True)
class Transposition:
    status: str
    by: str
    note: str

    @property
    def rank(self) -> str:
        return LANG_RANK[self.status]


def transpositions(root: Path = Path(".")) -> dict[tuple[str, str, str], Transposition]:
    """`{(ref, first @ID, second @ID): Transposition}` from `rulings/line_swap`.

    `first` is the line the print sets above, `second` the one below it, and the text
    reads `second` then `first`. They must be consecutive lines of one block, which
    the generator checks; a row whose lines are not is dead, and `ruling check` says
    so."""
    return {(ref_of_line(r["first"]), r["first"], r["second"]):
            Transposition(status_of(r), r["by"], r["note"])
            for r in stored(root, "line_swap")}


#: **What one occurrence of an entity's form means**, where no rule may say: the
#: alias is `auto: no` (*bear*, the animal or the verb), several entries claim it,
#: or the form stands inside a longer native name. Keyed by the line's `@ID`
#: and the form as the page sets it. `entity` is the entry it means
#: (`class:slug`), or `none`: not a mention of anything the store holds (the verb
#: *to bear*, *Mäˊᵋmi* inside *Mäˊᵋmi-piˊlhɪn*).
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


def nth_form(form: str, before: str) -> str:
    """`form` as a row of this one copy names it, `before` being what its line prints first."""
    form = occurrence_form(form)
    return f"{form}#{occurrence_form(before).count(form) + 1}"


def occurrences(root: Path = Path(".")) -> dict[tuple[str, str, str], Occurrence]:
    """`{(ref, line @ID, form): Occurrence}` from `rulings/entity_link`. A form that
    starts on one line and runs onto the next is keyed by the line it starts on."""
    return {(ref_of_line(r["line"]), r["line"], occurrence_form(r["form"])):
            Occurrence(r["entity"], status_of(r), r["by"], r["note"])
            for r in stored(root, "entity_link") if r["line"]}


def no_entry(root: Path = Path(".")) -> frozenset[str]:
    """The names ruled to need no entry, for the whole book: `rulings/entity_link`'s rows
    with no line."""
    return frozenset(r["form"] for r in stored(root, "entity_link") if not r["line"])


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


def references_here(root: Path = Path(".")) -> dict[tuple[str, str], str]:
    """`{(page, the reference as `figrefs.label` says it): what it means}`: an id of
    `targets.note_id`'s, or `none` for another work's."""
    return {(r["page"], r["cites"]): r["means"] for r in stored(root, "reference_here")}


def band_seen(lines: list[tuple[str, str]]) -> str:
    """A band's identity as ruled: its lines' `@ID`s and text, in order.

    Not the anchor, which is the first and last `@ID` and decides whether a ruling
    applies. This decides whether someone looks again: a ruling whose band has moved
    still applies, and `ruling check` lists it as moved."""
    import hashlib
    h = hashlib.sha256()
    for line_id, text in lines:
        h.update(f"{line_id}\0{unicodedata.normalize('NFD', text)}\n".encode())
    return h.hexdigest()[:10]


def blocks(root: Path = Path(".")) -> dict[tuple[str, str, str], BlockRuling]:
    """`{(ref, first line @ID, last line @ID): BlockRuling}` from `rulings/band`.

    Keyed by the band's two end lines, which `gt/ocr/` never renumbers: re-cut the band
    and the ruling applies to nothing, and the band asks again. A zone's own id is
    re-minted on every save and is no anchor."""
    return {(ref_of_line(r["first"]), r["first"], r["last"]):
            BlockRuling(r["kind"], status_of(r), r["by"], r["seen"])
            for r in stored(root, "band")}


def seen_now(root: Path, table: str, row: dict) -> str:
    """The fingerprint of what a page join, a swap or a runover judges, as the text now
    stands (`band_seen`): the two lines either side of the turn, the two swapped, the one.
    `""` where they are not there to read."""
    from .generate import text_neighbour
    from .text import book
    b = book(root)
    if table == "page_join":
        before = text_neighbour(row["page"], root, -1)
        if before is None or not {before, row["page"]} <= set(b.refs):
            return ""
        ends, opens = (b._flow(b.cut(r)["blocks"]) for r in (before, row["page"]))
        if not (ends and opens):
            return ""
        ids = [ends[-1]["words"][-1]["at"][-1][0], opens[0]["words"][0]["at"][0][0]]
    else:
        ids = [row[c] for c in ("line", "first", "second") if c in row]
    pages = {r for i in ids if (r := ref_of_line(i)) in b.refs}
    text = {r["line_id"]: r.get("text") or "" for p in pages for r in b.lines(p)}
    return band_seen([(i, text[i]) for i in ids]) if set(ids) <= set(text) else ""


def seen_by(root: Path) -> Callable[[str, dict], str]:
    """What the `seen` of a row is now, for every table whose `seen` the harness fills. The
    encyclopedia is read once, and only for a link: the entries its form could mean (`none`
    where it has none), blank for a name ruled for the whole book, which is dead once an
    entry has it."""
    from .entities import could_mean
    meant_by = cache(lambda: could_mean(root))

    def seen(table: str, r: dict) -> str:
        if table != "entity_link":
            return seen_now(root, table, r)
        return " ".join(meant_by()(NTH.sub("", r["form"]))) or "none" if r["line"] else ""
    return seen


def as_printed(root: Path = Path(".")) -> dict[tuple[str, str], str]:
    """`{(line @ID, form): note}`: spellings ruled to be what the book prints there, a blank
    line meaning the whole book. **Only what someone other than its writer has read over**:
    else a reader who misread a letter could switch off the check that would catch it."""
    return {(r["line"], r["form"]): r["note"] for r in stored(root, "as_printed")
            if r["review"] == "ed" or r["review"] not in (UNREAD, r["by"])}


def meant(root: Path, ref: str = "") -> frozenset[str]:
    """The spellings no check asks about: those ruled for the whole book and, given a page,
    those ruled on a line of it."""
    return frozenset(form for line, form in as_printed(root)
                     if not line or ref and ref_of_line(line) == ref)


def stands(root: Path, line: str, form: str) -> bool:
    """Does the line, or the caption, still hold the form? With no line: does the book
    print it anywhere, as a word or a part a hyphen marks off?"""
    from .detectors import whole
    from .text import book
    b, ref = book(root), ref_of_line(line)
    if not line:
        word = whole(form, re.I if form.isascii() else 0)
        return any(map(word.search, b.everything))
    if line.startswith("fig:"):
        cap = b.captions(ref).get(line.rpartition("/")[2])
        words = cap["words"] if cap else []
    else:
        ids = {r["index"]: r["line_id"] for r in b.lines(ref)} if ref in b.refs else {}
        words = [w for i, ws in (b.by_line(ref) if ids else ()) if ids.get(i) == line
                 for w in ws]
    return form in unicodedata.normalize("NFD", " ".join(w["text"] for w in words))


#: Structure patches: a `MainZone-Other` band's table, list, verse or dialogue,
#: one TEI file each, named by the band's first line `@ID`. Tracked, unlike the pages
#: beside them in `tei/`.
PATCHES = "tei/patches"
TEI_NS = "http://www.tei-c.org/ns/1.0"
#: What a patch may set at its top. At least one must be structure, or there must be
#: several: a band that is only a paragraph, a quotation or a heading is a `rulings/band`
#: row, and a footnote of one paragraph needs saying by nobody. `closer` is what a preface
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
#: the patch's `status` and file; no `@xml:lang`, which is `rulings/language`'s. An id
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
    if len(names) < 2 and not any(n in PATCH_STRUCTURE for n in names):
        raise Malformed(f"{where}: no {', '.join(PATCH_STRUCTURE)} — a band that "
                        "is only a paragraph or a quotation is a rulings/band row")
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


def stored(root: Path, table: str) -> list[dict[str, str]]:
    """This book's rows of one table."""
    from . import rulings_db
    return rulings_db.stored(root, table)


#: The tables whose row with no line is for the whole book.
BOOKWIDE = ("as_printed", "entity_link")
#: Who may have made a stored row; `unrecorded` is for those older than the database.
MADE_BY = re.compile(r"ed|(?:model:)?unrecorded|model:[^\s:|]+")


def check_row(where: str, table: str, r: dict[str, str]) -> None:
    """Refuse a full row that cannot stand by itself, whoever reads or writes it."""
    def no(why: str) -> Malformed:
        return Malformed(f"{where}: {why}")
    if not re.fullmatch(rf"{UNREAD}|ed|model:[^\s:|]+", r["review"]):
        raise no(f"review {r['review']!r} — `{UNREAD}`, `model:NAME` or `ed`")
    if not MADE_BY.fullmatch(r["by"]):
        raise no(f"by {r['by']!r} — `ed`, or `model:NAME`")
    if r["by"] == "ed" and r["review"] != "ed":
        raise no("a ruling by `ed` is a human's act, so reviewed by `ed`")
    for c in ("line", "first", "second", "last"):
        if c in r and not ref_of_line(r[c]) and (r[c] or table not in BOOKWIDE):
            raise no(f"line {r[c]!r} does not say its page")
    if "lang" in r:
        r["lang"] = _lang_row(where, r["form"], r["lang"])
    elif table == "dictionary":
        try:
            r["tags"] = tidy(r["tags"])
        except ValueError as e:
            raise no(str(e)) from e
    elif table == "compound":
        try:
            native_part(r["form"], r["part"])
        except Malformed as e:
            raise no(str(e)) from e
    elif table == "entity_link":
        if not r["form"]:
            raise no("the form is required")
        if r["entity"] != "none" and not _ENTITY_ID.fullmatch(r["entity"]):
            raise no(f"entity {r['entity']!r} — an entry, `class:slug`, or `none`")
        if not r["line"] and r["entity"] != "none":
            raise no("with no line it says that the name needs no entry, `none`: a name an "
                     "entry has everywhere is an entry's spelling, in its file")
    elif table == "reference_pattern":
        if why := why_not(r["kind"], r["name"], r["pattern"]):
            raise no(why)
    elif table == "misprint":
        if not (r["printed"] and r["corrected"]):
            raise no("printed and corrected are required")
        if r["printed"] == r["corrected"]:
            raise no("the correction is the printed text")
    elif table == "line_swap":
        if r["first"] == r["second"]:
            raise no("a line is not transposed with itself")
    elif table == "band":
        if r["kind"] not in BLOCK_KINDS:
            raise no(f"kind {r['kind']!r} — one of {', '.join(BLOCK_KINDS)}")
        if not r["seen"]:
            raise no("seen is required: `ruling open --kind band` prints it")
    elif table == "hyphen":
        if r["ruling"] not in (*HYPHEN_RULINGS, "join") or not r["word"] or (
                r["ruling"] != "join" and "-" not in r["word"]):
            raise no(f"{r['word']!r} {r['ruling']!r} — a hyphenated word and one of "
                     f"{', '.join(HYPHEN_RULINGS)}, or a word and join")
    elif table == "page_join":
        try:
            r["page"] = norm_ref(r["page"])
        except ValueError as e:
            raise no(str(e)) from e
        if r["ruling"] not in SEAM_RULINGS:
            raise no(f"ruling {r['ruling']!r} — one of {', '.join(SEAM_RULINGS)}")
        if not r["note"] and r["by"] != "ed":
            raise no("a seam ruling overrides the witnesses, so it says why")
    elif table == "doubt":
        from .rulings_db import TABLES
        if r["about"] not in TABLES or r["about"] == table or not r["named"]:
            raise no(f"about {r['about']!r} named {r['named']!r} — a table and the row of it "
                     "that is doubted")
        if not r["note"]:
            raise no("a doubt says why, for the editor")
    elif table == "picture_text":
        try:
            picture = image_value(r["picture"])
        except ValueError as e:
            raise no(str(e)) from e
        if picture == "none":
            raise no("`none` names no picture")
        if not r["alt"]:
            raise no("alt is required")
        letters = [len(unicodedata.normalize("NFC", r[c])) for c in ("alt", "longer")]
        if letters[0] > ALT:
            raise no(f"alt is {letters[0]} letters, and Kindle takes {ALT}")
        if r["longer"] and letters[1] <= letters[0]:
            raise no("longer is no longer than alt: leave it blank")
    elif table in ("as_printed", "figure_number", "editorial_note", "see_also",
                   "reference_here"):
        if "page" in r:
            try:
                r["page"] = norm_ref(r["page"])
            except ValueError as e:
                raise no(str(e)) from e
        if table == "editorial_note":
            if not (r["src"] and r["says"]):
                raise no("src and says are required")
            if set("⟦⟧") & set(r["says"]):
                raise no("⟦ ⟧ are the note's own frame, not its words")
        elif table == "see_also":
            if not (r["src"] and r["goes_to"]):
                raise no("src and goes_to are required")
        elif not r["note"] and r["by"] != "ed":
            raise no("a note is required: it says how this is known")
        elif table == "as_printed" and not r["form"]:
            raise no("the form is required")
        elif table == "figure_number" and not (
                r["box"] and re.fullmatch(r"none|\d+( \d+)*", r["number"])):
            raise no(f"box {r['box']!r} number {r['number']!r} — a box, and its figure's "
                     "number, several with a space between, or `none`")
        elif table == "reference_here" and not (
                r["cites"] and re.fullmatch(r"none|note-\d-\d{3}-\d+", r["means"])):
            raise no(f"cites {r['cites']!r} means {r['means']!r} — a reference as `tei "
                     "book` lists it, and `note-PP-NNN-N` or `none`")


def clash(table: str, rows: list[dict], plates: Set[str] = frozenset()) -> str:
    """Why these rows cannot stand together, their keys being all different, or `""`.
    `plates` are the leaves that number their own figures from 1."""
    if table == "line_swap":
        lines = [r[c] for r in rows for c in ("first", "second")]
        if twice := next((n for n in lines if lines.count(n) > 1), ""):
            return f"line {twice} is transposed twice"
    if table == "figure_number":
        pages: dict[str, set[str]] = {}
        for r in rows:
            for n in r["number"].split() if r["page"] not in plates else ():
                pages.setdefault(n, set()).add(r["page"])
        if n := next((n for n, on in pages.items() if n != "none" and len(on) > 1), ""):
            return f"figure {n} is on {' and '.join(sorted(pages[n]))}"
    if table == "reference_pattern":
        return incomplete((r["kind"], r["name"]) for r in rows)
    return ""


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


class There(NamedTuple):
    """The same word in another book: its stem, what it is called, the form, and in short
    what it means there, blank where that book does not say."""
    book: str
    title: str
    form: str
    means: str


class Meaning(NamedTuple):
    """What a form means, a row of `rulings/dictionary`. `word` names the form this one is a
    spelling of (`Kukuˊlpɪn` for `Kukuˊlpin`), whose own `word` is blank. `gloss` is the
    page's words for it, copied as printed: one piece bare (`rich in reindeer`), several
    with the page's marks round each (`“people,” “folk”`). `description` says what the form
    is, in the row-writer's words. **All `#llm`, whatever the language's row carries.**"""

    form: str
    word: str
    gloss: str
    description: str
    #: What it is of its word, or, with no `word`, by itself: `plural` (`harness/tags.py`).
    tags: str = ""
    #: The same word in another book, and what that one says of it.
    there: There | None = None
    #: A longer note, shown on the word's card and nowhere else.
    remark: str = ""
    #: Whether the editor has said yes to the row: what the note's rank goes by, and whose
    #: `there` is.
    approved: bool = False


def dictionary(root: Path = Path(".")) -> dict[str, Meaning]:
    """`{form: Meaning}` from `rulings/dictionary`, each `same_as` followed."""
    from . import rulings_db as db
    rows, books = stored(root, "dictionary"), {}
    for stem in {r["same_as"].partition(":")[0] for r in rows if r["same_as"]}:
        books[stem] = (book_title(db.root_of(root, stem)),
                       {r["form"]: _row(r) for r in db.of_book(root, stem, "dictionary")})

    def there(same_as: str) -> There | None:
        stem, _, form = same_as.partition(":")
        if not same_as:
            return None
        title, theirs = books[stem]
        m = meaning(theirs, form)
        return There(stem, title, form, "" if m is None else
                     gloss_line(theirs, m) if m.tags else in_short(m))
    return {r["form"]: _row(r)._replace(there=there(r["same_as"])) for r in rows}


def _row(r: dict) -> Meaning:
    return Meaning(r["form"], r["word"], r["gloss"], r["description"], r["tags"],
                   remark=r["remark"], approved=r["review"] == "ed")


def book_title(root: Path) -> str:
    """What a book is called in a line about another: its header's short title, or its title."""
    from lxml import etree

    from .layout import stem
    p = Path(root) / "tei" / "corpus-header.xml"
    if not p.is_file():
        return stem(root)
    doc, at = etree.parse(str(p)), "string((//*[local-name()='titleStmt']/*[@type='{}'])[1])"
    return " ".join((doc.xpath(at.format("short")) or doc.xpath(at.format("main"))
                     or stem(root)).split())


def headword(rows: dict[str, Meaning], form: str) -> str:
    """The word a spelling belongs to: its row's `word`, or itself."""
    r = rows.get(form)
    return r.word if r is not None and r.word else form


def meaning(rows: dict[str, Meaning], form: str) -> Meaning | None:
    """The row whose cells say what `form` means: its own, what the page printed for this
    spelling, else its word's; None where neither says anything. **A plural is not its
    word's meaning**: a tagged form with no cells of its own takes those of another spelling
    of it (`KEˊLET`, `keˊlet`), and is its own row where there is none (`gloss_line`)."""
    r = rows.get(form)
    if r is None or r.gloss or r.description or (r.there and not r.word):
        return r
    if r.tags:
        return next((x for x in rows.values() if r.word and (x.word, x.tags) == (r.word, r.tags)
                     and (x.gloss or x.description)), r)
    head = rows.get(r.word)
    return head if head is not None and (head.gloss or head.description or head.tags
                                         or head.there) else None


def in_quotes(gloss: str) -> str:
    """The book's words in curly quotes, unless they carry the page's own. Beside those, `…`
    stands between glosses from two places, each a quotation."""
    if "“" not in gloss:
        return gloss and f"“{gloss}”"
    return "; ".join(g if "“" in g else f"“{g}”" for g in gloss.split(" … "))


def described(description: str) -> str:
    """A description as a reader is shown it: its marks curly, which the store keeps straight
    (`_ENGLISH`), and a word the book has in a phrase alone led there, "in X"."""
    said = re.sub(r"^a word of (?!(?:the|an?|tale)\b)(?=[^,;]*[^\x00-\x7f])", "in ", description)
    if said.count('"') % 2 == 0:
        said = re.sub(r'"([^"]*)"', r"“\1”", said)
    return re.sub(r"(?<=[A-Za-z])'(?=[a-z]\b|\s|$)", "’", said)


def _said(row: Meaning) -> str:
    """The row's own cells, then the same word in another book with what it means there."""
    t = row.there
    also = "" if t is None else f"{t.form} in {t.title}" + (f" ({t.means})" if t.means else "")
    return " — ".join(p for p in (in_quotes(row.gloss), described(row.description), also)
                      if p)


#: The English a description opens with where the gloss is Russian.
_ENGLISH = re.compile(r'"[^"]+"(?:, "[^"]+")*')


#: What a description may open with that says nothing without what follows it.
_KINDS = frozenset({"interjection", "onomatopoeia", "vocable"})


def in_short(row: Meaning) -> str:
    """What a word means, for a bracket after its name: the gloss, in English where the
    description opens with that or another book has the word, else the head of the
    description. Its card has the rest.
    Empty for one that only says whose word it is."""
    if english := _ENGLISH.match(row.description):
        return re.sub('"([^"]*)"', r"“\1”", english.group())
    if row.there and row.there.means:
        return row.there.means
    # A Russian gloss is the page's own, and the description is what says it in English.
    if row.gloss and not (row.description and re.search("[а-я]", row.gloss)):
        return in_quotes(row.gloss)
    if row.description.startswith("a word of "):
        return ""
    # As far as the first stop that is in no bracket or quotation.
    for m in re.finditer("[;:]", row.description):
        head = row.description[:m.start()]
        if all(head.count(a) == head.count(b) for a, b in ("()", "“”")) \
                and head.count('"') % 2 == 0 and head not in _KINDS:
            return described(head)
    return described(row.description)


def gloss_line(rows: dict[str, Meaning], row: Meaning) -> str:
    """What a form means, in one line, for a reader: the book's words in curly quotes, then
    the description. A tagged form says first what it is of which word, **and what that word
    means**, so that nobody has to go and look: "plural of êˊtɪn (“owner”)". Both are `#llm`;
    the line is a reading."""
    own = _said(row)
    if not row.tags:
        return own
    head = rows.get(row.word)
    of = f"{row.tags} of {row.word}" if row.word else row.tags
    if head is not None and (means := in_short(head)):
        of += f" ({means})"
    return f"{of}: {own}" if own else of


def languages(root: Path = Path(".")) -> dict[str, tuple[str, str]]:
    """`{form: (lang, status)}` from `rulings/language`.

    The form is the lexicon's identity — the exact surface form, NFD, case kept —
    so `Keˊlet` and `keˊlet` are two rulings, as they are two cards."""
    return {r["form"]: (r["lang"], status_of(r)) for r in stored(root, "language")}


def not_native(root: Path = Path(".")) -> frozenset[str]:
    """The forms a language ruling says are not native: ruled `none`, or only languages
    outside Tier-1 (`bâton`, `Hälfte`, `s˙uda`)."""
    from .langs import is_tier1
    from .layout import native_langs
    native = native_langs(Path(root))
    return frozenset(form for form, (lang, _s) in languages(Path(root)).items()
                     if lang == NOT_FOREIGN or not any(is_tier1(c, native) for c in lang.split()))


def languages_here(root: Path = Path(".")) -> dict[tuple[str, str], tuple[str, str]]:
    """`{(line @ID, form): (lang, status)}` from `rulings/language_here`: a form ruled on one
    line apart from its own row. An `@ID` says its page and is the book's only one."""
    return {(r["line"], r["form"]): (r["lang"], status_of(r))
            for r in stored(root, "language_here")}


def languages_of(root: Path = Path(".")) -> dict[str, str]:
    """`{form: codes}`: every language a form is ruled to be of, by its own row or on any one
    line (`taˊn˙ñɪt`, which only lines rule). What a page's `mul` stands for."""
    out: dict[str, list[str]] = {}
    for form, lang in [*((f, v[0]) for f, v in languages(root).items()),
                       *((f, v[0]) for (_line, f), v in languages_here(root).items())]:
        out.setdefault(form, []).extend(lang.split())
    return {f: " ".join(dict.fromkeys(codes)) for f, codes in out.items()}


def is_phrase(form: str) -> bool:
    """A form of several words, `Qoˊrên vaˊɪrg̣ɪn`: a row about the run of them."""
    return len(form.split()) > 1


def phrases(root: Path = Path(".")) -> dict[str, tuple[str, str]]:
    """`{phrase: (lang, status)}`, the rows of `rulings/language` whose form is several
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
    """`{printed compound: native form}` from `rulings/compound`, at either status: the row
    moves no rank, only where the handle ends."""
    return {r["form"]: native_part(r["form"], r["part"])
            for r in stored(root, "compound")}


def _sweep(fn):
    """`fn` goes over many pages and writes no store: it looks once for a change in what
    the text is built from, not once a page (`text.held`)."""
    @wraps(fn)
    def held_still(*args, **kwargs):
        from .text import held
        with held():
            return fn(*args, **kwargs)
    return held_still


@_sweep
def compound_candidates(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The first pass over the half-English compounds: every hyphenated Tier-1
    form, not yet ruled, with a part the English lexicon holds. **A flag, not
    a verdict**: Chukchi has `ran`, `Ot`, `not`, `kama`, and a reading decides.
    `{form, count, english, refs}`."""
    from .context import tier1_terms
    from .detectors import _base_lexicon
    from .langs import is_tier1
    from .layout import native_langs

    lex, native, langs = _base_lexicon(root), native_langs(root), languages(root)
    ruled = {*compounds(root), *(f for f, (code, _) in langs.items()
                                 if not any(is_tier1(c, native) for c in code.split()))}
    # A misprint is asked about as the word it should be, which is the one a ruling names.
    fixed = {(ref_of_line(r["line"]), r["printed"]): r["corrected"]
             for r in stored(root, "misprint")}
    acc: dict[str, dict] = {}
    for done, ref in enumerate(refs, 1):
        if tick is not None:
            tick(ref, done, len(refs))
        for t in tier1_terms(ref, root, keys=False, printed=True):
            form = fixed.get((ref, t["text"]), t["text"])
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


def words_pending(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The word agent's worklist: every Tier-1 word on `refs` with something still to say
    of it, in the order the words first occur, with every place it stands. A word is here
    where nothing rules its language (`lang` blank); where it is native and the dictionary
    says nothing of it; and where a page's reader recorded something of it that its rows do
    not hold (`said`, on the line it was said of).

    By form, so every context is seen at once, which is also how a form set in two
    languages shows itself. **By word, once its language is ruled**: a spelling's
    occurrences join its word's, each saying which `spelling` it is, so a word is read once.

    Not asked about: a word whose dictionary row says, in its note, that the book says
    nothing of it, unless a reader recorded something after all; a form ruled to be no native
    word (`rôle`, `Hälfte`); nor one that a ratified alias gives a language, whose entry says
    what it is."""
    from .entities import alias_index, alias_langs, load
    from .generate import phrase_matcher
    from .judgements import said_of_words
    from .langs import is_tier1
    from .layout import native_langs
    native = native_langs(root)
    rows = {r["form"]: r for r in stored(root, "language")}
    here = {(r["line"], r["form"]): r for r in stored(root, "language_here")}
    aliases = alias_langs(alias_index(load(root)))
    held = dictionary(root)
    # Somebody has looked, and the book says nothing of these.
    silent = {r["form"]: held[r["form"]] for r in stored(root, "dictionary")
              if r["note"] and not r["word"]}
    said: dict[tuple[str, str], dict[str, str]] = {}
    for ref in refs:
        said |= said_of_words(ref, root)

    def wanted(form, _p, lid):
        r = here.get((lid, form)) or rows.get(form)
        if r is None:
            return form not in aliases
        if not any(is_tier1(c, native) for c in r["lang"].split()):
            return False
        m = meaning(held, form) or silent.get(form)
        return m is None or _news(said.get((lid, form)), r["lang"], m)

    matcher = phrase_matcher({f: (r["lang"], status_of(r)) for f, r in rows.items()
                              if is_phrase(f) and meaning(held, f) is None
                              and any(is_tier1(c, native) for c in r["lang"].split())})
    out: dict[str, dict] = {}
    for f in _occurrences(root, refs, wanted, near=2, tick=tick, phrases=matcher):
        form = f["form"]
        at = [{**o, "spelling": form, "said": said.get((o["line"], form), {})}
              for o in f["occurrences"]]
        r = rows.get(form) or next((here[o["line"], form] for o in at
                                    if (o["line"], form) in here), None)
        head = headword(held, form) if r else form
        r = rows.get(head) or r
        m = meaning(held, head) if r else None
        w = out.setdefault(head, {
            "form": head, "lang": r["lang"] if r else "", "note": r["note"] if r else "",
            "tags": m.tags if m else "",
            "same_as": f"{m.there.book}:{m.there.form}" if m and m.there else "",
            "gloss": m.gloss if m else "", "description": m.description if m else "",
            "spellings": [], "occurrences": []})
        w["spellings"].append(form)
        w["occurrences"] += at
    for w in out.values():
        w["count"] = len(w["occurrences"])
    return list(out.values())


def _news(said: dict[str, str] | None, lang: str, held: Meaning) -> bool:
    """Does what a page's reader recorded of a word say more than its rows do?"""
    if not said:
        return False
    if set(said.get("language", "").split()) - set(lang.split()):
        return True
    if held.tags and not (held.gloss or held.description):    # "spirits", of a word "spirit"
        return False
    there = held.there.means if held.there else ""
    have = set(re.findall(r"\w+", _norm(f"{held.gloss} {held.description} {there}")))
    return any(w not in have for f in ("meaning", "breakdown")
               for w in re.findall(r"\w+", _norm(said.get(f, ""))))


#: How alike two reductions must be for one to be shown beside the other, and how many are.
ALIKE, ALIKE_SHOWN = 0.8, 4


def alike(root: Path, forms: list[str]) -> dict[str, list[dict]]:
    """`{form: its likest dictionary words}`, for a reader to say whether a form is one of
    them spelt another way (`Teˊpän`, `Teˊpqän`). A question, never a link: the likeness is
    of letters, their marks and case dropped (`marks.reduction`)."""
    from difflib import SequenceMatcher

    from .marks import handle_table, reduction
    table = handle_table(root)
    said = {r["form"]: r for r in stored(root, "dictionary")}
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


@_sweep
def _occurrences(root: Path, refs: list[str], wanted, near: int,
                 tick=None, phrases=None) -> list[dict]:
    """`{form, count, occurrences}` for every Tier-1 form on `refs` that
    `wanted(form, page, line @ID)` keeps, `near` lines either side. `phrases` is
    a `generate.phrase_matcher`: a phrase is no handle, so its words are found
    in order over the page's lines, and it stands on the line it opens on. A misprint
    corrected is asked about as the word it should be, where that is a native one."""
    from . import keying
    from .apparatus import folio_index, folio_of
    from .context import tier1_terms
    from .detectors import EDGE_PUNCT, bears_inventory, tier2
    from .layout import stem_for
    from .lines import page_lines
    from .marks import stemmer
    from .readings import text_source
    from .state import load_toc, toc_containing
    from .text import book

    toc = load_toc(root)
    titles = {e["id"]: e["title"] for e in toc}
    fidx = folio_index(root)
    fixed = {(r["line"], r["printed"]): r["corrected"] for r in stored(root, "misprint")}
    # A word the print parts with a space (`3-134`'s `Eˊrmeč ɪn`) is its first piece's, and
    # the other pieces are no words.
    parted: dict[tuple[str, str], str] = {}
    for (line, printed), corrected in [*fixed.items()]:
        if len(pieces := printed.split()) > 1 and len(corrected.split()) == 1:
            parted |= {(line, x.strip(EDGE_PUNCT)): "" for x in pieces[1:]}
            parted[line, pieces[0].strip(EDGE_PUNCT)] = corrected
    sounds, stem = keying.rules(root), stemmer(root)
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
            on = lid if rec else f"fig:{ref}/{lid.removeprefix('fig:')}"
            if parted.get((on, form)) == "":
                continue
            if now := fixed.get((on, form)) or parted.get((on, form)):
                now = stem(now.strip(EDGE_PUNCT))
                if tier2(now, sounds) or not bears_inventory(now, sounds):
                    continue
                form = now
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


def _book_text(root: Path) -> tuple[str, ...]:
    """The book's text, every page, as one string four times: lines joined by a
    space; with a line-end hyphen closed; with it kept and the space dropped
    (`entrance-` / `room`) — so a quote is found whichever way the reader rejoined a
    broken word; and as the book is read, its broken words settled and its captions in. A
    book that glosses word by word adds each gloss whole (`glossed.printed`).
    A page with misprints stands twice, as printed and as corrected. Normalized by `_norm`, casefolding included: a quote begun
    mid-sentence with its first word's case changed is not a misquotation.

    Kept while the pages and the misprints stand: a sitting saves one meaning after another."""
    from . import rulings_db
    from .names import caption_runs
    from .text import _files, book
    root = Path(root).resolve()
    read = book(root)
    if "normed" not in read.__dict__:
        # `streams` reads through a page turn, past the notes and the running head.
        words = [w["text"] for run in read.streams() for *_, b in run for w in b["words"]]
        caps = [w for _, ws in caption_runs(read) for w in ws]
        read.__dict__["normed"] = _norm(" ".join([*words, *caps]))
    seen = _files(root), rulings_db.digest(root, "misprint")
    if (had := _BOOK_TEXT.get(root)) is None or had[0] != seen:
        from .glossed import printed
        from .readings import text_refs
        # A gloss under its word runs on over a second row, which no reading order joins.
        had = _BOOK_TEXT[root] = seen, (*_gather_text(root),
                                        *map(_norm, printed(root, text_refs(root))))
    return *had[1], read.__dict__["normed"]


#: What `_book_text` gave last for a book, and what it was gathered from.
_BOOK_TEXT: dict[Path, tuple[tuple[str, str], tuple[str, ...]]] = {}


def _gather_text(root: Path) -> tuple[str, str, str]:
    from .lines import page_lines
    from .readings import text_refs, text_source
    spaced, closed, kept = [], [], []
    wrong: dict[str, list[tuple[str, str]]] = {}
    for (_, line, printed), e in errata(root).items():
        wrong.setdefault(line, []).append((printed, e.corrected))
    for ref in text_refs(root):
        recs = list(page_lines(text_source(ref, root)[0], root, ref=ref))
        lines, right = [r.get("text") or "" for r in recs], []
        for r, text in zip(recs, lines, strict=True):
            for printed, corrected in wrong.get(r["line_id"], ()):
                text = text.replace(printed, corrected)
            right.append(text)
        for page in (lines, right) if right != lines else (lines,):
            spaced.append(" ".join(page))
            closed.append(re.sub(r"-\s+(?=\S)", "", " ".join(page)))
            kept.append(re.sub(r"-\s+(?=\S)", "-", " ".join(page)))
    return tuple(_norm(" ".join(t)) for t in (spaced, closed, kept))


#: `ruling open --kind word` joins a line to its neighbours with ` / `, so a reader quoting
#: across a line break copies the marker. It is not the book's; read it as the
#: space the book text joins lines with.
_LINE_MARK = re.compile(r"\s+/\s+")


def _norm(s: str) -> str:
    return " ".join(_LINE_MARK.sub(" ", unicodedata.normalize("NFD", s)).casefold().split())


def quotes(note: str) -> list[str]:
    """The straight-quoted spans of a note, normalized as the book text is."""
    return [_norm(q) for q in _QUOTE.findall(note)]


def unprinted(gloss: str, book: tuple[str, ...]) -> bool:
    """True when a form row's gloss is not, word for word, in the book.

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
    whose every piece (between ellipses) stands in the book, of three words or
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
    for code, name in LANGS.items():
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
    from .readings import text_refs
    sorts, peoples = key_sorts(root), _peoples()
    ruled: dict[str, set[str]] = {}
    for r in [*stored(root, "language"), *stored(root, "language_here")]:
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
    for f in _occurrences(root, text_refs(root), lambda form, _p, _l: form in ckt,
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
    #: ruling on each would be written against: `ruling open --kind band` lists them.
    asked: list[dict] = field(default_factory=list)
    #: `{ref: (verdict, basis)}` for every gap the generator judged, keyed by the page
    #: after it: what `ruling open --kind page_join` asks, `rulings/page_join`'s anchors.
    gaps: dict[str, tuple[str, str]] = field(default_factory=dict)
    #: `{(ref, first, last): band_seen now}` — the band a patch was spliced into.
    patches: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: `{(ref, first, last): why}` — a patch whose band the generator reached and
    #: whose splice it refused: the text differs, or a link crosses a cell.
    refused: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: `{(ref, first, last): (marked-up text, band_seen)}` for every band no
    #: block ruling answered — what a patch for it is checked against
    #: (`ruling patch`).
    bands: dict[tuple[str, str, str], tuple[str, str]] = field(default_factory=dict)
    #: The same of every footnote and caption, which ask nothing: a caption's anchor is
    #: its box, `fig_2-030_002`, twice.
    small: dict[tuple[str, str, str], tuple[str, str]] = field(default_factory=dict)
    #: `{ref, line, text}` for every foot-text the generator found no marker at the head
    #: of, by its first line: a note running over from the page before, or a marker lost.
    unmarked: list[dict] = field(default_factory=list)
    #: `{(ref, line, printed)}` — the errata the generator set as `<choice>`.
    errata: set[tuple[str, str, str]] = field(default_factory=set)
    #: `{(ref, line, printed): why}` — an erratum whose line the generator
    #: reached and could not set: the string stands twice, or a span crosses it.
    errata_refused: dict[tuple[str, str, str], str] = field(default_factory=dict)
    #: The names the generator could not say the entry of, each where a row of
    #: `rulings/entity_link` would be keyed: `{ref, line, form, entries, why}`.
    names: list[dict] = field(default_factory=list)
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
    #: `{(ref, the reference as said)}`: every reference the generator read.
    references: set[tuple[str, str]] = field(default_factory=set)


#: What a dead row costs, by kind. `report` where its question comes back on its own.
#: `error` where nothing asks again: a dead `language_here` row falls through to the form's own,
#: the answer it was written to correct, and a dead erratum or transposition leaves the
#: text reading as printed, unmarked.
DEAD_COSTS = {"hyphen": "report", "note_runover": "report", "language": "report",
              "language_here": "error", "band": "report",
              "page_join": "report", "patch": "report", "misprint": "error",
              "entity_link": "report", "line_swap": "error",
              "as_printed": "report", "figure_number": "error",
              "reference_here": "error", "editorial_note": "report", "see_also": "report",
              "picture_text": "report"}


@_sweep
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


def pending(root: Path, refs: list[str], tick=None) -> tuple[list[dict], list[dict], list[dict]]:
    """The `MainZone-Other` bands no ruling answers, each with the `first`, `last` and
    `seen` a `rulings/band` row is written against, and `small`, whether it is set in the
    type the book sets an extract in; the notes with no marker; and the names whose entry no
    rule can say. The generator's own lists: a band it resolved by the ToC, or by a ruling,
    is not here."""
    used, _ = _consult(root, refs, tick)
    return [{**b, "small": _small(root, b)} for b in used.asked], used.unmarked, used.names


#: The zones the book's body type is measured in.
_BODY = ("MainZone-P", "MainZone-Continued")
#: A band's lines stand closer than this share of the body's where its type is small.
#: Measured 2026-12-27 on *The Chukchee*'s ruled bands of more than one line: the small-type
#: ones 45 to 49 px, the body 57 to 63, none between.
SMALL = 0.88


def _small(root: Path, band: dict) -> str:
    """`yes` or `no`; blank for a band of one line, which has no step to measure."""
    from .text import book
    b = book(root)
    here = b.lines(band["ref"])
    ids = [r["line_id"] for r in here]
    step = _step(here[ids.index(band["first"]):ids.index(band["last"]) + 1])
    if not step:
        return ""
    at, body = b.refs.index(band["ref"]), []
    for d in range(len(b.refs)):                    # the nearest pages that set body type
        for i in {at - d, at + d}:
            if 0 <= i < len(b.refs):
                body += _steps([r for r in b.lines(b.refs[i]) if r.get("zone") in _BODY])
        if len(body) >= 20:
            break
    return ("yes" if step < SMALL * median(body) else "no") if body else ""


def _step(lines: list[dict]) -> float:
    got = _steps(lines)
    return median(got) if got else 0


def _steps(lines: list[dict]) -> list[float]:
    """From each line's baseline to the next, down the page, a skipped line left out."""
    ys = []
    for r in lines:
        n = [float(x) for x in str(r.get("baseline") or "").replace(",", " ").split()]
        ys.append(sum(n[1::2]) / len(n[1::2]) if n else None)
    got = [b - a for a, b in pairwise(ys) if a is not None and b is not None and b > a]
    return [g for g in got if g < 1.5 * median(got)]


def dead(root: Path, refs: list[str], tick=None) -> dict:
    """Every ruling the generator joins whose anchor no longer resolves.

    Builds each page in memory and lists every row the generator never reached. `refs`
    should be every generatable page: a ruling consulted only on a page left out reads
    as dead. Writes nothing.
    """
    return unreached(root, refs, *_consult(root, refs, tick))


def unreached(root: Path, refs: list[str], used: Consulted, unbuilt: list[dict]) -> dict:
    """`dead`, from a build of `refs` that has already been made."""
    from .entities import alias_index, load, match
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
            rows.append({"kind": "note_runover", "key": f"{ref} {line}",
                         "cost": DEAD_COSTS["note_runover"],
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
                                "through to its row in rulings/language"})
    ruled_seams = seams(root)
    for ref in sorted(ruled_seams):
        if used.gaps.get(ref, ("", ""))[1] != "ruled":
            rows.append({"kind": "page_join", "key": ref, "cost": DEAD_COSTS["page_join"],
                         "why": "no generated page has a text page before it to "
                                "join; the ruling applies to nothing"})
    ruled_blocks = blocks(root)
    moved = []
    for key, b in ruled_blocks.items():
        ref, first, last = key
        if key not in used.blocks:
            rows.append({"kind": "band", "key": f"{ref} {first}…{last}",
                         "cost": DEAD_COSTS["band"],
                         "why": "no MainZone-Other band left unresolved runs from "
                                "this line to that one; the band asks again"})
        elif used.blocks[key] != b.seen:
            # Moved is not dead: the generator still applies the ruling, but the
            # band's text is not what it was ruled on (`band_seen`).
            moved.append({"kind": "band", "key": f"{ref} {first}…{last}",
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
                         "why": "a rulings/band row rules this band"
                                if key in ruled_blocks else
                                "no MainZone-Other band runs from this line to that "
                                "one, nor a footnote or caption; a band asks again"})
        elif used.patches[key] != p.seen:
            moved.append({"kind": "patch", "key": label, "ruled": p.source,
                          "status": p.status,
                          "seen": f"{p.seen} -> {used.patches[key]}"})
    ruled_errata = errata(root)
    for key in ruled_errata:
        ref, line, printed = key
        if key not in used.errata:
            rows.append({"kind": "misprint", "key": f"{ref} {line} {printed}",
                         "cost": DEAD_COSTS["misprint"],
                         "why": used.errata_refused.get(
                             key, "the line does not print this string")})
    ruled_occurrences = occurrences(root)
    for key in ruled_occurrences:
        if key not in used.occurrences:
            ref, line, form = key
            rows.append({"kind": "entity_link", "key": f"{ref} {line} {form}",
                         "cost": DEAD_COSTS["entity_link"],
                         "why": used.occurrences_refused.get(
                             key, "no unlinked hit of this form starts on this line")})
    nowhere = no_entry(root)
    idx = alias_index(store) if nowhere else {}
    for form in sorted(nowhere):
        now = [i for h in match(form, idx) if (h["start"], h["end"]) == (0, len(form))
               for i in h["ids"]]
        if now or not stands(root, "", form):
            rows.append({"kind": "entity_link", "key": f"/{form}",
                         "cost": DEAD_COSTS["entity_link"],
                         "why": f"{' and '.join(now)} has the name now" if now else
                                "the book does not print this name"})
    ruled_transpositions = transpositions(root)
    for key in ruled_transpositions:
        if key not in used.transpositions:
            ref, first, second = key
            rows.append({"kind": "line_swap", "key": f"{ref} {first} {second}",
                         "cost": DEAD_COSTS["line_swap"],
                         "why": used.transpositions_refused.get(
                             key, "the page does not set these two lines")})
    odd = [(r["line"], r["form"]) for r in stored(root, "as_printed")]
    rows += [{"kind": "as_printed", "key": f"{line} {form}".strip(),
              "cost": DEAD_COSTS["as_printed"],
              "why": f"the {'line' if line else 'book'} does not print this form"}
             for line, form in odd if not stands(root, line, form)]
    from .figures import check_number_patches
    rows += [{"kind": "figure_number", "key": f"{b['ref']} {b['box']}",
              "cost": DEAD_COSTS["figure_number"], "why": b["rule"]}
             for b in check_number_patches(root)]
    from . import picture_text
    rows += [{"kind": "picture_text", "key": b["picture"],
              "cost": DEAD_COSTS["picture_text"], "why": b["why"]}
             for b in picture_text.unreached(root)]
    ruled_references = references_here(root)
    rows += [{"kind": "reference_here", "key": " ".join(k),
              "cost": DEAD_COSTS["reference_here"],
              "why": "the page prints no such reference"}
             for k in ruled_references if k not in used.references]
    from . import editorial, see_also
    rows += editorial.lost(root, refs) + see_also.lost(root, refs)
    from .rulings_db import FINGERPRINTED, key
    for table in FINGERPRINTED:
        for r in stored(root, table):
            now = seen_now(root, table, r) if r["seen"] else ""
            if now and now != r["seen"]:
                moved.append({"kind": table, "key": " ".join(key(table, r)),
                              "ruled": r.get("ruling", ""), "status": status_of(r),
                              "seen": f"{r['seen']} -> {now}"})
    seen, gone = seen_by(root), {r["key"] for r in rows if r["kind"] == "entity_link"}
    for r in stored(root, "entity_link"):
        where = f"{ref_of_line(r['line'])} {r['line']} {r['form']}"
        if r["seen"] and where not in gone and (
                {*(now := seen("entity_link", r)).split()}
                - {*r["seen"].split(), r["entity"], "none"}):
            moved.append({"kind": "entity_link", "key": where, "ruled": r["entity"],
                          "status": status_of(r), "seen": f"{r['seen']} -> {now}"})
    counts = {"hyphen": len(_hyphen_table(root)), "note_runover": len(note_runovers(root)),
              "language": len(languages(root)),
              "language_here": len(languages_here(root)),
              "band": len(ruled_blocks), "page_join": len(ruled_seams),
              "patch": len(ruled_patches), "misprint": len(ruled_errata),
              "entity_link": len(ruled_occurrences) + len(nowhere),
              "line_swap": len(ruled_transpositions), "as_printed": len(odd),
              "figure_number": len(stored(root, "figure_number")),
              "reference_here": len(ruled_references),
              "editorial_note": len(stored(root, "editorial_note")),
              "see_also": len(stored(root, "see_also")),
              "picture_text": len(stored(root, "picture_text"))}
    summary = {k: f"{n - len({r['key'] for r in rows if r['kind'] == k})}/{n} live"
               for k, n in counts.items()}
    return {"summary": summary, "dead": rows, "moved": moved, "unbuilt": unbuilt,
            "ok": not any(r["cost"] == "error" for r in rows)}
