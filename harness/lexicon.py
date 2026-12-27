"""The edition lexicon: what an editor has written about one Tier-1 form.

**A file holds only what nothing can derive**: an editor's note, and an editor's links to
other forms. The pronunciation (`ipa.impute`), the attestations (`lookup.index`), the
language (`rulings/language`) and the book's own gloss (`ids.glossary`) are derived on
every load and must never be copied in, where they would go stale unseen. **A form with
no file is not missing**: nobody has written about it, and its card renders in full from
the derived half.

**The identity is the exact surface form, NFD, and carries no language.** The book sets
one word two ways (`Čeˊwɪn` on 1-042, `Čeˊwin` on 1-052, ruled a real ambiguity in
`rulings/as_printed`); these are two entries, and `see:` may point one at the other
without asserting they are one word. A language in the id would leave every form
`rulings/language` has not ruled unaddressable.

**A file is named by its form's address** (`addresses.lexicon_name`), the `<stem>-<hash8>`
its card is served at, and `check` refuses any other name. Not by its typeable key: keys
can differ only in case (`Aiˊwan`/`aiˊwan`), which a case-insensitive filesystem collapses
to one file, and can contain a colon.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from . import addresses, names
from .layout import shared
from .marks import handle_key, handle_table

LEXDIR = "edition/lexicon"

#: As in the entity store: `lexicon new` writes `proposed`, and only a human moves an
#: entry on.
STATUSES = ("proposed", "ratified")

_HDR = re.compile(r"^#\s+(\S.*?)\s*$", re.M)
_FIELD = re.compile(r"^-\s+([a-z]+):\s*(.*?)\s*$", re.M)
_SECTION = re.compile(r"^##\s+(.+?)\s*$", re.M)

#: The one authored section. A misspelt heading is a parse error, not an empty entry.
NOTE = "editor's note"


class Malformed(ValueError):
    """A file the parser will not guess at. The message names the file and why.

    A `ValueError` because `cli.main` catches only concrete built-in types; a plain
    `Exception` would reach the user as a traceback.
    """


def lex_dir(root: Path = Path(".")) -> Path:
    return shared(root, LEXDIR)


def norm_form(form: str) -> str:
    """A form as this store keys it: NFD, inner whitespace collapsed.

    Folded silently, not gated: the files are hand-maintained, and a precomposed `ö` would
    otherwise be a silent miss.
    """
    return unicodedata.normalize("NFD", " ".join(form.split()))


def path_for(form: str, root: Path = Path(".")) -> Path:
    """Where `form`'s entry lives: its address's last segment, `.md`."""
    return lex_dir(root) / f"{addresses.lexicon_name(norm_form(form))}.md"


def parse(text: str, where: str = "", root: Path = Path(".")) -> dict:
    """One lexicon file's text → its record. Raises `Malformed` on anything unclear."""
    text = unicodedata.normalize("NFD", names.read(text, root, LEXDIR, where))
    at = f"{where}: " if where else ""
    m = _HDR.search(text)
    if not m:
        raise Malformed(
            f"{at}no heading. The first line is `# <form>`, and the form is the "
            f"identity — the exact string as the page sets it, no language "
            f"prefix and no slug")
    form = norm_form(m.group(1))
    if not form:
        raise Malformed(f"{at}the heading names no form")

    first = _SECTION.search(text)
    head = text[:first.start()] if first else text
    fields: dict[str, list[str]] = {}
    for f in _FIELD.finditer(head):
        fields.setdefault(f.group(1), []).append(f.group(2))

    def one(key: str) -> str:
        v = fields.get(key, [])
        if len(v) > 1:
            raise Malformed(
                f"{at}`{key}:` given {len(v)} times; it takes one value")
        return v[0] if v else ""

    status = one("status")
    if status not in STATUSES:
        raise Malformed(
            f"{at}status {status!r} — one of {', '.join(STATUSES)}")
    sections: dict[str, str] = {}
    marks = list(_SECTION.finditer(text))
    for i, s in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        name = s.group(1).strip().lower()
        if name != NOTE:
            raise Malformed(
                f"{at}section `## {s.group(1)}` — the only authored section is "
                f"`## {NOTE}`. Glosses, attestations and pronunciation are "
                f"derived on every load and must not be written here")
        sections[name] = text[s.end():end].strip("\n")

    return {
        "form": form,
        "status": status,
        # A pointer, never a claim that the two are one word. The inverse is derived at
        # render time and never written.
        "see": norm_form(one("see")),
        # **The same word in another notation**, as the other text prints it: the
        # editor's link (`lexicon link`), `#ed`, which outranks anything the
        # correspondence table finds (`counterpart.reading`). Unlike `see:`, a claim that
        # the two are one word.
        "counterpart": norm_form(one("counterpart")),
        "note": sections.get(NOTE, "").strip(),
    }


def set_field(text: str, key: str, value: str, where: str = "") -> str:
    """`text` with field `key` set to `value`: the line replaced where there is one,
    else added after `- status:`. Through `_FIELD` and over the region `parse`
    reads, for `set_status`'s reason."""
    at = f"{where}: " if where else ""
    first = _SECTION.search(text)
    head = text[:first.start()] if first else text
    status_end = None
    for m in _FIELD.finditer(head):
        if m.group(1) == key:
            s, e = m.span(2)
            return text[:s] + value + text[e:]
        if m.group(1) == "status":
            # The value's end, not the match's: `_FIELD`'s trailing `\s*` runs on through
            # the blank lines to the next heading.
            status_end = m.end(2)
    if status_end is None:
        raise Malformed(f"{at}no `- status:` field above the first `##` section")
    return text[:status_end] + f"\n- {key}: {value}" + text[status_end:]


def attested_elsewhere(root: Path) -> set[str] | None:
    """Every form a text's counterpart table matches against — the other text's
    ratified index — over the workspace's texts that declare one, or None where
    none does. What a `counterpart:` must name."""
    from . import counterpart, intertext
    out: set[str] | None = None
    for t in intertext.texts(root).values():
        tab = counterpart.table(t)
        if tab is not None:
            out = (out or set()) | set(counterpart.other_index(t, tab)["forms"])
    return out


def linked_text(root: Path) -> Path:
    """The text whose forms a `counterpart:` names: the one the workspace's first
    counterpart table matches against."""
    from . import counterpart, intertext
    return next(tab.other_root(t) for t in intertext.texts(root).values()
                if (tab := counterpart.table(t)) is not None)


def set_status(text: str, status: str, where: str = "") -> str:
    """Move an entry's `status`, keyed off the line the parser actually reads.

    **Never a literal replace of `- status: proposed`.** `_FIELD` also accepts
    `- status:proposed`, and `parse` reads fields only from the text before the first
    `## section`, so a literal match could land inside the editor's note, rewrite that
    prose and report a ratification that did not happen. Hence `_FIELD` itself, over the
    region `parse` reads.
    """
    if status not in STATUSES:
        raise ValueError(f"status {status!r} — one of {', '.join(STATUSES)}")
    at = f"{where}: " if where else ""
    first = _SECTION.search(text)
    head = text[:first.start()] if first else text
    for m in _FIELD.finditer(head):
        if m.group(1) == "status":
            s, e = m.span(2)          # the value alone, not the line
            return text[:s] + status + text[e:]
    raise Malformed(
        f"{at}no `- status:` field above the first `##` section — that is where "
        f"`parse` reads it, so an entry without one does not load either")


@names.one_look()
def load(root: Path = Path(".")) -> dict:
    """The whole store, keyed by form. An absent store is `{}`, not an error."""
    d = lex_dir(root)
    if not d.is_dir():
        return {}
    out = {}
    for p in sorted(d.glob("*.md")):
        rec = parse(p.read_text(encoding="utf-8"), where=str(p), root=root)
        out[rec["form"]] = {**rec, "slug": p.stem, "path": str(p)}
    return out


@names.one_look()
def check(root: Path = Path(".")) -> dict:
    """The store's gate. Reports; the caller decides what a non-empty list means."""
    d = lex_dir(root)
    errors: list[str] = []
    unkeyable: list[dict] = []
    doubtful: list[dict] = []
    by_form: dict[str, str] = {}
    store: dict[str, dict] = {}

    for p in sorted(d.glob("*.md")) if d.is_dir() else []:
        try:
            text = p.read_text(encoding="utf-8")
            rec = parse(text, where=str(p), root=root)
            errors += names.loose(text, root, LEXDIR, str(p))
            doubtful += names.doubtful(text, root, LEXDIR, str(p))
        except (Malformed, names.Unnamed) as e:
            errors.append(str(e))
            continue
        rec = {**rec, "slug": p.stem, "path": str(p)}
        if rec["form"] in by_form:
            errors.append(
                f"{p}: form {rec['form']!r} is already the identity of "
                f"{by_form[rec['form']]}. Two files, one entry")
        by_form[rec["form"]] = str(p)
        want = addresses.lexicon_name(rec["form"])
        if p.stem != want:
            errors.append(
                f"{p}: named {p.stem!r}, but its heading's address is {want!r}. "
                f"A file is named by its form (`lexicon new` writes it so)")
        try:
            handle_key(rec["form"], handle_table(root))
        except ValueError as e:
            # Reported, never an error: the entry is fine, but with no typeable key
            # `lexicon lookup` cannot find it by one.
            unkeyable.append({"form": rec["form"], "slug": p.stem,
                              "why": str(e)})
        store[rec["form"]] = rec

    for form, rec in store.items():
        if rec["see"] and rec["see"] not in store:
            errors.append(
                f"{rec['path']}: `see: {rec['see']}` resolves to no entry. It "
                f"names another form's heading exactly, and a pointer to "
                f"nothing reads as a resolved one")
        if rec["see"] == form:
            errors.append(f"{rec['path']}: `see:` points at its own form")

    # **A link names a form the other text prints**, or it is a spelling nobody
    # printed passed off as one that was. Read only where some entry links.
    linked = {f: r for f, r in store.items() if r["counterpart"]}
    if linked:
        known = attested_elsewhere(root)
        for rec in linked.values():
            if known is None:
                errors.append(f"{rec['path']}: `counterpart:` but no text in the "
                              "workspace declares a counterpart table to link into")
            elif rec["counterpart"] not in known:
                errors.append(
                    f"{rec['path']}: `counterpart: {rec['counterpart']}` is no "
                    "ratified form of the other text. Link the form exactly as "
                    "it is printed there")

    # `rulings/` gives the cards their languages, so a malformed table is this
    # gate's error too.
    from . import rulings
    langs: dict = {}
    here: dict = {}
    try:
        langs = rulings.languages(root)
        rulings.dictionary(root)
        rulings.compounds(root)
        here = rulings.languages_here(root)
    except rulings.Malformed as e:
        errors.append(f"{rulings.DIR}/{e}")

    return {"entries": len(store),
            "proposed": sum(1 for r in store.values()
                            if r["status"] == "proposed"),
            "languages": len(langs),
            "languages_proposed": sum(1 for v in langs.values() if v[1] == "proposed"),
            "languages_here": len(here),
            "unkeyable": unkeyable,
            "doubtful": doubtful,
            "errors": errors,
            "ok": not errors}
