"""An entry changed by hand: as a form on its card shows it, given another identity, or taken
out. The screens' (`web/edition.py`, `cards.py`) and `entity rename`'s.

What the editor saves is the editor's, approved as it is written; what they left as it
was keeps who wrote it. Every change is tried on the store before it is made, and
rebuilds the pages it reaches.
"""
from __future__ import annotations

import re
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

from . import annotations
from . import entities as E
from . import rulings_db as db
from .atomic import write_atomic
from .entity_file import EntryFile
from .entity_variants import repeated
from .layout import page_files, ref_of, stem, workspace_texts
from .names import expand, stored

EDITOR = ("ed", "ed")


def lock(root: Path) -> AbstractContextManager:
    """The one every writer of rulings and entries takes, where there is a database."""
    return db._alone(root) if db._there(db.home(root)) else nullcontext()


def lay(files: dict[Path, str | None]) -> dict[Path, str | None]:
    """Write these files, None being gone, and return them as they were."""
    was = {p: p.read_text(encoding="utf-8") if p.exists() else None for p in files}
    for p, text in files.items():
        if text is None:
            p.unlink(missing_ok=True)
        else:
            write_atomic(p, text)
    return was


def of_store(files: dict[Path, str | None], root: Path) -> dict[Path, str | None]:
    """Those of these files that are the entry store's, which `entities.check` tries."""
    return {p: t for p, t in files.items() if p.is_relative_to(E.ent_dir(root))}


def with_spelling(root: Path, store: dict, ident: str, form: str, by: str, lang: str = "",
                  auto: str = "no", note: str = "", shared: bool = False
                  ) -> tuple[Path, str, dict]:
    """An entry with one spelling more: its file, what that would hold, and the store as it
    would be. Writes nothing."""
    rec = store[ident]
    p = Path(rec["path"])
    text = p.read_text(encoding="utf-8")
    # Another text's row is no bar to this text's own, but it is to one every text reads.
    own = ("", stem(root))
    if form in {t["form"] for t in E.parse(text, where=str(p), root=root)["aliases"]
                if shared or t["text"] in own}:
        raise ValueError(f"{ident}: already lists {form!r}. `parse` refuses a "
                         f"form twice, so this would break the file it wrote")
    e = EntryFile.read(text)
    e.add(stored(form, root, E.ENTDIR), "" if shared else stem(root), E.written_by(by), lang,
          auto, stored(note, root, E.ENTDIR))
    text = e.text()
    whole = E.parse(text, where=str(p), root=root)
    for _, why in repeated({ident: whole["aliases"]}, root):
        raise ValueError(f"{ident}: {why}")
    after = E.for_text(whole, root)
    return p, text, {**store, ident: {**rec, **after}}


# --- the form -----------------------------------------------------------------------------

def _shown(raw: str, root: Path) -> str:
    return expand(raw, root).text


def _tables(e: EntryFile, root: Path) -> list[tuple[bool, list[list[str]]]]:
    """The spellings this book sees: every book's, then its own."""
    return [(shared, e.tables.get(E.ALIASES if shared else f"{E.ALIASES}: {stem(root)}", []))
            for shared in (True, False)]


def fields(ident: str, root: Path) -> dict | None:
    """What the form on an entry's card holds, or None where there is no such entry."""
    p = E.path_for(ident, root)
    if ident.startswith(f"{E.DISAMBIG}:") or not p.exists():
        return None
    e = EntryFile.read(p.read_text(encoding="utf-8"))
    cls, slug = E.split_id(ident)
    gloss = _shown(e.gloss, root)
    return {"id": ident, "cls": cls, "slug": slug, "name": _shown(e.name, root),
            "inside": e.get("within") or e.get("part-of"),
            "position": "\n".join(v for k, v in e.fields if k == "geo"),
            "description": "" if gloss == E.UNWRITTEN else gloss,
            "spellings": [{"was": _shown(r[0], root), "form": _shown(r[0], root), "lang": r[1],
                           "auto": r[2], "note": _shown(r[3], root), "shared": shared}
                          for shared, rows in _tables(e, root) for r in rows]}


def put_inside(e: EntryFile, inside: str) -> None:
    """What an entry is inside, under the name its class has for that."""
    geo = E.split_id(e.ident)[0] in E.GEO_CLASSES
    e.set("within", inside if geo else "")
    e.set("part-of", "" if geo else inside)


def _filled_in(e: EntryFile, said: dict, root: Path) -> None:
    """The form's fields put into the entry, what is as it was left untouched."""
    def key(text: str) -> str:
        return stored(" ".join(text.split()), root, E.ENTDIR)
    was = fields(e.ident, root)
    cls, slug = said["cls"], said["slug"].strip()
    touched = False
    if (new := f"{cls}:{slug}") != e.ident:
        E.split_id(new)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            raise ValueError(f"{slug!r} is no slug: small letters and figures, joined by hyphens")
        e.ident, touched = new, True
    if said["name"].strip() != was["name"]:
        e.name, touched = key(said["name"]) or e.name, True
    inside = said["inside"].strip()
    if inside != was["inside"] or cls != was["cls"]:
        put_inside(e, inside)
        touched = True
    if said["position"].split() != was["position"].split():
        e.set("geo", *(" ".join(v.split()) for v in said["position"].splitlines()))
        touched = True
    text = said["description"].replace("\r\n", "\n").strip()
    if text != was["description"].strip():
        e.gloss, touched = stored(text, root, E.ENTDIR) or E.UNWRITTEN, True

    kept = {s["was"]: s for s in said["spellings"] if s.get("was")}
    for _, rows in _tables(e, root):
        rows[:] = [r for r in rows if _shown(r[0], root) in kept]
        for r in rows:
            s = kept[_shown(r[0], root)]
            before = [_shown(r[0], root), r[1], r[2], _shown(r[3], root)]
            now = [s[k].strip() for k in ("form", "lang", "auto", "note")]
            if now != before:
                r[:4] = [key(now[0]), now[1], now[2], key(now[3])]
                r[4:] = EDITOR
    e.read_by("ed", stem(root))
    if touched:
        e.mark(*EDITOR)
    for s in said["spellings"]:
        if not s.get("was") and s["form"].strip():
            e.add(key(s["form"]), "" if s.get("shared") else stem(root), EDITOR,
                  s["lang"].strip(), s["auto"], key(s["note"]))


def save(ident: str, said: dict, root: Path) -> dict:
    """The form as the editor left it, taken in whole: `{id, pages}`, the pages rebuilt; or
    `{error}`, and then nothing is changed."""
    with lock(root):
        p = E.path_for(ident, root)
        if fields(ident, root) is None:
            return {"error": f"no entry {ident}"}
        e = EntryFile.read(p.read_text(encoding="utf-8"))
        try:
            _filled_in(e, said, root)
            return _made(root, ident, e.ident, e.text())
        except ValueError as err:
            return {"error": str(err)}


def describe(paths: list[Path], root: Path, write: bool) -> tuple[list[dict], list[str]]:
    """Many entries' descriptions out of tables of `entry | description`, all or none: each
    that changes as `{id, was, now}`, and why they may not go in. An entry keeps its marks,
    and no page is built, since none shows a description."""
    rows, errors, files = [], [], {}
    with lock(root):
        for cols, body in (t for p in paths for t in db._tables(p.read_text(encoding="utf-8"))):
            if cols != ("entry", "description"):
                errors.append(f"a table of {' | '.join(cols)}: it is entry | description")
                continue
            for r in body:
                ident = r[0]
                if ident.startswith(f"{E.DISAMBIG}:"):
                    errors.append(f"{ident} is a card: its account is written in its file")
                    continue
                p = E.path_for(ident, root)
                if len(r) != 2 or not p.exists():
                    errors.append(f"{ident}: {len(r)} cells, not 2" if p.exists()
                                  else f"no entry {ident}")
                    continue
                if p in files:
                    errors.append(f"{ident} is there twice")
                    continue
                e = EntryFile.read(p.read_text(encoding="utf-8"))
                was, e.gloss = e.gloss, stored(r[1], root, E.ENTDIR) or E.UNWRITTEN
                files[p] = e.text()
                if was != e.gloss:
                    rows.append({"id": ident, "was": was, "now": e.gloss})
        if not errors and files:
            errors = [_named(x, root) for x in E.check(root, would=files)["errors"]]
        if write and not errors:
            lay({p: files[p] for p in (E.path_for(r["id"], root) for r in rows)})
    return rows, errors


def delete(ident: str, root: Path) -> dict:
    """An entry taken out, unless something points to it."""
    with lock(root):
        if fields(ident, root) is None:
            return {"error": f"no entry {ident}"}
        if why := E.pointing(ident, root):
            return {"error": f"{ident} is still named by {'; '.join(why[:8])}"
                             + (f" and {len(why) - 8} more" if len(why) > 8 else "")}
        return _made(root, ident, "", None)


def _made(root: Path, old: str, new: str, text: str | None) -> dict:
    """The one file changed, moved or gone, every file that names it after it, and the pages
    behind it."""
    from .refresh import rebuild
    before = E.load(root)
    files: dict[Path, str | None] = {E.path_for(old, root): text}
    if new and new != old:
        if E.path_for(new, root).exists():
            return {"error": f"{new} is an entry already"}
        files = {E.path_for(old, root): None, E.path_for(new, root): text.replace(
            f"[[{old}]]", f"[[{new}]]"), **renamed(old, new, root)}
    got = E.check(root, would=of_store(files, root))
    if got["errors"]:
        return {"error": "; ".join(_named(x, root) for x in got["errors"][:3])}
    was = lay(files)
    try:
        if new and new != old:
            with db.one_save(root) as save:
                save.wrote(*files)
                db.renamed(root, old, new)
    except BaseException:
        lay(was)
        raise
    return {"id": new, "pages": rebuild(root, {old, new} - {""}, before, E.load(root))}


def _named(error: str, root: Path) -> str:
    """What the gate says of a file, said of its entry."""
    return re.sub(rf"{re.escape(str(E.ent_dir(root)))}/([\w-]+)/([\w-]+)\.md", r"\1:\2", error)


# --- another identity -----------------------------------------------------------------------

def renamed(old: str, new: str, root: Path) -> dict[Path, str]:
    """Every other file that names an entry by its identity, naming it `new`: entries, word
    cards, and the notes of each book."""
    # `[^\\S\\n]*`, not `\\s*`, which would eat the blank line before `## aliases`. `geo:` is
    # safe without testing the member's kind: a point or a shape never equals an identity.
    field = re.compile(rf"^(-[^\S\n]+(?:(?:within|part-of|geo):|attaches:[^\S\n]*entity:|"
                       rf"members:(?:.*[^\S\n])?)[^\S\n]*){re.escape(old)}(?=[^\S\n]|$)", re.M)
    paths = [p for p in E.ent_dir(root).glob("*/*.md") if p != E.path_for(old, root)]
    paths += [Path(r["path"]) for b in workspace_texts(root) for r in annotations.load(b).values()]
    out = {}
    for p in dict.fromkeys(paths):
        was = p.read_text(encoding="utf-8")
        now = field.sub(rf"\g<1>{new}", was.replace(f"[[{old}]]", f"[[{new}]]"))
        if now != was:
            out[p] = now
    return out


def linking(ident: str, root: Path) -> list[dict]:
    """Every page of this workspace whose `@ref` names an identity, and how often."""
    out = []
    for book in workspace_texts(root):
        d = book / "tei"
        for p in sorted(page_files(d, ".xml", book)) if d.is_dir() else []:
            if n := p.read_text(encoding="utf-8").count(f'ref="{ident}"'):
                out.append({"book": book, "ref": ref_of(p.stem, book), "links": n})
    return out
