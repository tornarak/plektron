"""`harness entity` — the encyclopedia store, and the gate over it.

The store is human-authored and tracked, so every writing verb reports and writes only on
`--commit`. `check` is the store's *internal* gate; `tei validate` gates every pointer
*into* the store from a page, and neither implies the other. `occurrences` is measurement
and never gates.
"""
from __future__ import annotations

from pathlib import Path

import click

from ..entities import (
    ALIASES,
    DISAMBIG,
    ENTDIR,
    ENTITY_CLASSES,
    UNPRINTED,
    Malformed,
    alias_index,
    approved,
    cards,
    check,
    load,
    misnamed_unprinted,
    occurrences,
    path_for,
    seen,
    spell_geo,
    split_id,
    written_by,
)
from ..entity_file import EntryFile, approve_text
from ..geo import index as geo_index
from ..lacks import KINDS as LACKS
from ..layout import stem
from ..names import keyed
from ..parallel import ptrack
from ..render import progress
from ._common import (
    action,
    add_all,
    arg,
    group,
    opt,
    out,
    prose,
    require_any,
    verdict,
    with_key,
)


def register(cli):
    by = lambda p: opt(p, "--by", required=True, metavar="WHO",
                       help="who writes it: `ed` for the editor, or `model:NAME`")
    g = group(cli, "entity",
              "the encyclopedia: one markdown file per entity, keyed "
              "`class:slug`. The referent of every @ref in the corpus and the "
              "source of the alias vocabulary the TEI generator applies by "
              "rule")

    p = action(g, "new", run_new,
               help="scaffold an entry. What the editor writes is approved; a "
               "model's waits for `entity approve`"
               "\n\nID: `class:slug`, e.g. `person:bogoras`")
    arg(p, "ident", metavar="ID")
    by(p)
    opt(p, "--canonical", required=True, metavar="NAME",
        help="the display name, written into the heading. Not an alias unless "
             "you also pass it as one — how a thing is titled and how the book "
             "spells it in running prose are different questions")
    opt(p, "--alias", "aliases", multiple=True, metavar="FORM",
        help="a form that means this entity, added at `auto: no`. Raising one "
             "to `auto: once` or `auto: yes` is a separate act, done in the "
             "file or the browser, "
             "because it licenses a link nobody will be asked about. A form "
             "in a book's notation is `{key}`; one no book prints, `{=…}`")
    opt(p, "--lang", metavar="CODE",
        help="the language every `--alias` on this run is a name in, e.g. `ckt` "
             "or `ru`. Shortest BCP-47, the same string a page writes in "
             "`xml:lang`. Left off, the aliases are filed with the language "
             "unstated, which `entity check` counts rather than refuses")
    opt(p, "--within", metavar="ID",
        help="the entity that contains this one, `class:slug`. The atlas's "
             "whole structure, and the only thing that puts a location "
             "somewhere rather than merely on a map — a tributary inside its "
             "trunk, a village inside its basin")
    opt(p, "--part-of", metavar="ID",
        help="what this entity *belongs to*, `class:slug`, where `--within` "
             "says where it *is*. A subgroup of a people, a work inside a "
             "larger work. Nothing drawing a map reads it; a people with no "
             "geography of its own falls back along it for a bound, which is "
             "the one place the two meet")
    opt(p, "--geo", "geos", multiple=True, metavar="MEMBER",
        help="where this entity is: a point `LAT LON`, a shape in edition/geo/ "
             "`kind:slug`, or another entity `class:slug` whose extent it "
             "takes. Repeatable, and the field is the union of its members. "
             "**Identifying a name Bogoras wrote in 1904 with a polygon a "
             "modern service returned is a human's act**, which is why a shape "
             "is typed here and never matched by name: `watershed:main` and the "
             "English word are one keystroke apart. `harness geo list` names "
             "every shape")
    opt(p, "--authority", metavar="KEY",
        help="the entry in edition/authorities.json this entity is the work of, "
             "e.g. `steller1774`. What puts the full printed title on the card "
             "without the entry restating it — the title lives in the "
             "authorities store, which read it off the Authorities Quoted "
             "pages, and a copy here would be the one that goes stale")
    opt(p, "--commit", is_flag=True,
        help="write it. Without this the file is reported and not created")

    p = action(g, "alias", run_alias,
               help="add one alias row to an entry that exists. **For the "
               "form's fidelity, and for nothing else** — a `link:` or a "
               "`within:` is a line of ASCII a text editor sets as well as a "
               "flag would, but an alias is a native form, and typing one by "
               "hand is where this store gets hurt: an `i` for an `ɪ`, an "
               "apostrophe for `ˊ`, and neither shows in the file afterwards. "
               "So a form in a book's notation is named by its **key in "
               "braces**, `{Kulu'c^i}`, and refused typed; English and plain "
               "Russian are typed as they are"
               "\n\nID: `class:slug`   FORM: `{key}`, or a plain word")
    arg(p, "ident", metavar="ID")
    arg(p, "form", metavar="FORM")
    by(p)
    opt(p, "--lang", metavar="CODE",
        help="the language the form is a name in, from `harness/langs.py`. "
             "Omitted means *unstated*, which most of the store says and which "
             "is a different claim from a wrong code")
    opt(p, "--auto", type=click.Choice(["yes", "once", "no", "unprinted"]), default="no",
        show_default=True,
        help="how widely a rule may link the form. `yes` every occurrence; "
             "`once` the first on each page and the rest bare, which is what a "
             "name the book sets thousands of times wants; `no` never, and a "
             "reader is asked on every hit; `unprinted` is a name no book here "
             "prints, never looked for. **`auto` is the author's "
             "declaration**, so the default is the one that claims least. "
             "`yes` and `once` license a link, at `#llm` until the editor has "
             "approved the row, and the pages it is on are built again")
    opt(p, "--note", metavar="TEXT",
        help="the note cell, shown to a reader — what else the form means, or what "
             "kind of spelling it is. Attestation is the card's")
    opt(p, "--shared", is_flag=True,
        help="put the row in `## aliases`, which every text reads, rather than "
             "this text's `## aliases: STEM`, which only its pages link by [off]")
    opt(p, "--commit", is_flag=True,
        help="write it. Without this the row is reported and not added")

    p = action(g, "add", run_add,
               help="an agent's batch, whole or not at all: new entries, spellings of new and "
               "old ones, and the rulings that go with them, a name that needs no entry or the "
               "entry one means on its line. An entry that is there already is refused, and so "
               "is a spelling the book does not print or, of a round, one set to link by rule "
               "whose lines were not in the batch. Any number may run at once. Report by "
               "default\n\nFILE: tables of `entry | name | within | part_of | authority | "
               "description`, of `entry | spelling | auto | note`, and of `ruling about`'s "
               "columns.")
    arg(p, "batches", nargs=-1, required=True, metavar="FILE...")
    by(p)
    opt(p, "--round", "round_", default="", metavar="ID",
        help="the round this batch belongs to, which `ruling queue` opened [none]")
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    p = action(g, "describe", run_describe,
               help="give many entries the descriptions a table has for them, all or none, and "
               "print each old beside new. An entry keeps its marks, so the table is what the "
               "editor has seen and agreed to. Report by default\n\nFILE: a table of `entry | "
               "description`, a blank cell for none.")
    arg(p, "tables", nargs=-1, required=True, metavar="FILE...")
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    p = action(g, "open", run_open,
               help="what the entries themselves lack, counted by kind: the editor's "
               "approval, a second reader, a name two claim, a description, a position, the "
               "short name the book prints for a cited work. With --kind, those rows. What "
               "the text leaves open about a name is `ruling open`'s. Always exits 0")
    opt(p, "--kind", type=click.Choice(tuple(LACKS)), default=None,
        help="list the rows of this kind [counts]")

    p = action(g, "locate", run_locate,
               help="set or replace an existing entry's `geo:` members, its "
               "`frame:` box, or both. **The act that puts a name on the "
               "map**, and it is a human's: a coordinate for a toponym Bogoras "
               "wrote in 1904, or the judgement that two sourced polygons are "
               "one speaker area, is an assertion about the world that no rule "
               "may make. `entity open --kind position` is the worklist "
               "this answers a row of. One ID, because the flags name one "
               "entity's fields"
               "\n\nID: `class:slug`, e.g. `place:chukchi-peninsula`",
               constraints=(require_any("geos", "frame"),))
    arg(p, "ident", metavar="ID")
    opt(p, "--geo", "geos", multiple=True, metavar="MEMBER",
        help="a point `LAT LON` — two WGS84 decimal degrees, latitude then "
             "longitude, `66.05 -169.6`, negative longitudes west as the "
             "store's sources write them; or a shape in edition/geo/ `kind:slug`; "
             "or another entity `class:slug`, whose extent this one takes. "
             "**Repeatable, and it replaces rather than appends** — every "
             "`--geo` on one run is the complete new member list, because a "
             "flag that only added would have no way to take a member off. The "
             "field is the union of what it holds")
    opt(p, "--frame", metavar="W S E N",
        help="four WGS84 decimal degrees — west south east north — saying where "
             "the map should *look*, which is a different question from where "
             "the entity *is*. Longitude first, unlike `--geo`, because this is "
             "a box; east may exceed 180, the atlas's frame being continuous "
             "across the antimeridian. Two cases earn one: a container with no "
             "shape, whose viewBox is otherwise the union of everything beneath "
             "it and so is set by whichever descendant strays farthest; and a "
             "shape dense with members, which frames on its parent by default "
             "and so draws its settlements on top of each other")
    opt(p, "--commit", is_flag=True,
        help="write it. Without this the change is reported and not made")

    action(g, "check", run_check,
           help="the store gate: every file parses, every class is known, every "
           "heading agrees with its directory, every `within:` resolves and the "
           "chain is acyclic, and no form is rule-linked for two entities at "
           "once — which would be a rule licensed to link a string that is "
           "genuinely ambiguous. Exit 1 on any of it. Collisions that are not "
           "errors are still reported: an ambiguous form is the normal state and "
           "the generator surfaces it as a question")

    p = action(g, "list", run_list,
               help="every entry: id, who wrote it and who has read it, canonical name "
               "and alias count. Unapproved entries first")
    opt(p, "--class", "cls", type=click.Choice(tuple(ENTITY_CLASSES)),
        help="only the entries of this class [all]")

    p = action(g, "show", run_show,
               help="whole records, aliases and gloss included"
               "\n\nID: `class:slug`; several are allowed")
    arg(p, "idents", nargs=-1, required=True, metavar="ID")

    p = action(g, "rename", run_rename,
               help="move an entity to a new identity, re-pointing every "
               "entry, word card, note and ruling that names it. **The identity is "
               "what every @ref holds**, so this is cheap only while the corpus "
               "holds few of them: every page holding the old @ref is regenerated "
               "from the moved store — a @ref asserts that a string names an "
               "entity, and a rename moves neither side of that, only the "
               "pointer's spelling"
               "\n\nOLD and NEW are both `class:slug`; the class may change too",
               constraints=())
    arg(p, "old", metavar="OLD")
    arg(p, "new", metavar="NEW")
    opt(p, "--canonical", metavar="NAME",
        help="the new display name. **The old one is filed as an alias**, "
             "because `detectors.entity_forms` splits canonicals into the "
             "corpus's proper-noun dictionary — retitling without it would "
             "drop the book's own spelling out of the dictionary silently. "
             "Skipped where the entry already lists the form")
    opt(p, "--commit", is_flag=True,
        help="write it. Without this every edit is reported and none is made")

    p = action(g, "approve", run_approve,
               help="the editor's yes to an entry and to every spelling this text "
               "sees, or to a card's account. **The human act**: a rule's links by these "
               "forms go from `#llm` to `#mz`"
               "\n\nID: `class:slug`; several are allowed")
    arg(p, "idents", nargs=-1, required=True, metavar="ID")
    opt(p, "--commit", is_flag=True, help="write the change")

    p = action(g, "occurrences", run_occurrences,
               help="where an entity appears, by two routes: the @ref links "
               "already written into tei/, and the alias hits nobody "
               "has linked. The second is the interesting one — a large unlinked "
               "count on an approved entity means pages generated before the entry "
               "was approved, and `tei generate` will link them on the next run. "
               "Measurement; never gates"
               "\n\nID: `class:slug`; several are allowed")
    arg(p, "idents", nargs=-1, metavar="ID")
    add_all(p, "every entity in the store")


def _store(a) -> dict:
    return load(a.root)


def _keyed(a, text: str) -> str:
    """What a command writes into an entry: a rare form by its key (`names.stored`)."""
    from ..names import stored
    return stored(text, a.root, ENTDIR)


def _resolve(a, store: dict) -> list[str]:
    """The ids named on the command line, refused before any work if one is unknown."""
    if getattr(a, "all", False):
        if a.idents:
            raise ValueError("--all with named ids: name them or sweep, not both")
        return sorted(store)
    if not a.idents:
        raise ValueError("name at least one id, or --all for the whole store")
    ids = [str(i) for i in a.idents]
    for i in ids:
        split_id(i)               # form first, so `bogoras` is a clear message
    missing = [i for i in ids if i not in store]
    if missing:
        raise ValueError(f"no such entity: {', '.join(missing)}")
    return ids


def run_new(a) -> int:
    ident = str(a.ident)
    split_id(ident)
    p = path_for(ident, a.root)
    if p.exists():
        out(a, {"id": ident, "path": str(p), "wrote": False,
                "means": "already exists"})
        return 1
    marks = written_by(a.by)
    e = EntryFile(ident, _keyed(a, prose(a, a.canonical, "--canonical")),
                  [("by", marks[0]), ("review", marks[1])], {ALIASES: []})
    for key, values in (("within", [a.within]), ("part-of", [a.part_of]), ("geo", a.geos),
                        ("authority", [a.authority])):
        e.set(key, *(v or "" for v in values))
    # In this text's table: a form is proposed for the book it was met in, and moving it to
    # `## aliases` says it means the same in every other.
    e.rows(stem(a.root))
    for t in a.aliases:
        e.add(_keyed(a, prose(a, t, "--alias")), stem(a.root), marks, (a.lang or "").strip())
    text = e.text()
    # Parsed before it is written, so a bad option fails here and not at the next `check`.
    from ..entities import parse
    parse(text, where=str(p), root=a.root)
    if a.commit:
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            # `x`, not `w`: several agents may propose into the store at once, and the
            # loser of a race for one slug must be told, not overwrite the winner.
            with open(p, "x", encoding="utf-8") as fh:
                fh.write(text)
        except FileExistsError:
            out(a, {"id": ident, "path": str(p), "wrote": False,
                    "means": "already exists — written while this ran"})
            return 1
    out(a, {"id": ident, "path": str(p), "wrote": bool(a.commit),
            "means": "written" if a.commit
                     else "would write — pass --commit"})
    return 0


def run_locate(a) -> int:
    store = _store(a)
    ident = str(a.ident)
    split_id(ident)
    rec = store.get(ident)
    if rec is None:
        out(a, {"id": ident, "wrote": False, "means": "no such entity"})
        return 1

    p = Path(rec["path"])
    e, rows = EntryFile.read(p.read_text(encoding="utf-8")), []
    if a.geos:
        # **Replaces the whole member list**, so "was" shows every member going away.
        members = [" ".join(str(v).split()) for v in a.geos]
        rows.append({"id": ident, "field": "geo",
                     "was": ", ".join(spell_geo(rec)) or "—",
                     "now": ", ".join(members), "wrote": bool(a.commit)})
        e.set("geo", *members)
    if a.frame:
        value = " ".join(str(a.frame).split())
        rows.append({"id": ident, "field": "frame",
                     "was": " ".join(f"{v:g}" for v in rec["frame"])
                     if rec["frame"] else "—",
                     "now": value, "wrote": bool(a.commit)})
        e.set("frame", value)
    text = e.text()

    # Parsed before it is written, as in `run_new`.
    from ..entities import geo_refs, geo_shapes, parse
    got = parse(text, where=str(p), root=a.root)
    unknown = [m for m in geo_shapes(got)
               if m not in geo_index(a.root)["shapes"]]
    if unknown:
        raise ValueError(
            f"{ident}: {', '.join(unknown)} names nothing in edition/geo/. "
            f"`harness geo list` names every shape")
    dangling = [m for m in geo_refs(got) if m not in store]
    if dangling:
        raise ValueError(
            f"{ident}: {', '.join(dangling)} names no entity. A `geo:` member "
            f"whose kind is an entity class is a reference, and this one "
            f"resolves to nothing")
    if a.commit:
        p.write_text(text, encoding="utf-8")
    out(a, rows)
    return 0


def run_check(a) -> int:
    try:
        with progress("reading the store") as tick:
            r = check(a.root, tick=tick)
    except (Malformed, ValueError) as e:
        out(a, [{"error": str(e)}], "errors", heading=True)
        return verdict(a, 1, "the store does not parse")
    try:
        with progress("looking for what no book prints") as tick:
            r["errors"] += misnamed_unprinted(a.root, tick)
    except (Malformed, ValueError) as e:
        # It needs the whole store, which one bad word keeps from loading. `check` reads a file
        # at a time and has said which word, and on what line.
        r["errors"] = r["errors"] or [str(e)]
    r["ok"] = not r["errors"]
    out(a, {k: v for k, v in r.items()
            if k not in ("collisions", "picture_rows", "doubtful", "errors", "ok")})
    if r["collisions"]:
        out(a, r["collisions"], "collisions", heading=True)
    if r["picture_rows"]:
        out(a, r["picture_rows"], "pictures", heading=True)
    if r["doubtful"]:
        out(a, r["doubtful"], "names like a book's word", heading=True)
    if r["errors"]:
        out(a, [{"error": e} for e in r["errors"]], "errors", heading=True)
    return verdict(a, 0 if r["ok"] else 1,
                   "the store is coherent" if r["ok"]
                   else "the store has defects; nothing was written")


def run_list(a) -> int:
    store = _store(a)
    with progress("listing") as tick:
        rows = [{"id": r["id"], "by": r["by"], "review": r["review"],
                 "canonical": r["canonical"],
                 "aliases": len(r["aliases"]),
                 "auto": sum(1 for t in r["aliases"] if t["auto"])}
                for r in ptrack(store.values(), tick) if a.cls in (None, r["class"])]
    # Unapproved first: the list is read as a worklist.
    rows.sort(key=lambda r: (approved(r), r["id"]))
    out(a, rows)
    return 0


def _show_cards(a, store: dict, ids: list[str]) -> None:
    """A word that means several entries: its card's file, or what the links make of it."""
    from ..entities import alias_index, card_claims, card_members, cards, disambiguations
    authored = cards(a.root)
    card_claims(store, authored)
    derived = disambiguations(alias_index(store))
    if missing := [i for i in ids if i not in authored and i not in derived]:
        raise ValueError(f"no such entity: {', '.join(missing)}")
    for i in ids:
        card, d = authored.get(i), derived.get(i, {"forms": [], "ids": []})
        out(a, {"id": i, "means": "one of several entries: the word alone does not say which",
                "members": " ".join(card_members(card, d["ids"])),
                "forms": ", ".join(keyed(f, a.root) for f in d["forms"]),
                "gloss": keyed((card or {}).get("gloss") or "", a.root)}, name=i, heading=True)


def run_show(a) -> int:
    store = _store(a)
    if words := [i for i in map(str, a.idents or ()) if split_id(i)[0] == DISAMBIG]:
        # A copy of the store, since the cards lend it their claims.
        _show_cards(a, _store(a), words)
        a.idents = [i for i in a.idents if str(i) not in words]
        if not a.idents and not getattr(a, "all", False):
            return 0
    ids = _resolve(a, store)
    for i in ids:
        r = store[i]
        out(a, {k: v for k, v in r.items()
                if k not in ("aliases", "gloss", "dir_class", "stem")}
            | {"gloss": keyed(r["gloss"], a.root)}, name=i, heading=True)
        out(a, with_key(r["aliases"], a.root), name=f"{i} aliases", heading=True)
    return 0


def run_alias(a) -> int:
    """Add one alias row to an entry that exists.

    **The verb is here for the form's fidelity**: a native form typed by hand goes wrong in
    ways the file does not show (an `i` for `ɪ`, an apostrophe for `ˊ`). So a form in a
    book's notation is named by its key, `{Kulu'c^i}`, refused typed (`names`), and
    written as its key.
    """
    from ..langs import ALIAS_LANGS, is_known

    store = _store(a)
    ident = str(a.ident)
    rec = store.get(ident)
    if rec is None:
        raise ValueError(f"no such entity: {ident}")

    form = prose(a, str(a.form), f"{ident}: the form").strip()
    note = prose(a, a.note, f"{ident}: --note")
    if not form:
        raise ValueError(f"{ident}: the form is empty")

    lang = (a.lang or "").strip()
    if lang and not is_known(lang):
        raise ValueError(
            f"{ident}: `{lang}` is not in the alias vocabulary. One of: "
            f"{', '.join(sorted(ALIAS_LANGS))}. A blank language is legal and "
            f"means unstated, which is a different claim from a wrong one")
    from ..entities import alias_index, auto_forms
    from ..entity_edit import with_spelling
    p, text, after = with_spelling(a.root, store, ident, form, a.by, lang, a.auto, note,
                                   a.shared)
    if a.commit:
        p.write_text(text, encoding="utf-8")

    # **A form changes the pages that print it**, licensed or not: a second claimant turns
    # a name's link into the card listing both.
    licensed = auto_forms(alias_index(after)).get(form) == ident
    out(a, {"id": ident, "form": form, "lang": lang or "—",
            "auto": a.auto, "expanded": form != str(a.form),
            "licensed": licensed, "wrote": bool(a.commit)})
    from ..refresh import refresh_pages

    # Re-read after a write, so what is applied is what the file says.
    stale = refresh_pages(a.root, _store(a) if a.commit else after, [ident],
                          write=bool(a.commit))
    if stale:
        # Named without a verb, so the heading reads true in both modes.
        out(a, [{"ref": r} for r in stale], "pages this changes", heading=True)
    return 0


def run_rename(a) -> int:
    from .. import rulings_db
    from ..entity_edit import lay, linking, lock, of_store, put_inside, renamed
    from ..refresh import rebuild
    old, new = str(a.old), str(a.new)
    split_id(new)
    with lock(a.root):
        store = _store(a)
        if old not in store:
            raise ValueError(f"no such entity: {old}")
        if new in store:
            raise ValueError(f"{new} already exists at {store[new]['path']}")
        rec, src, dst = store[old], path_for(old, a.root), path_for(new, a.root)
        e = EntryFile.read(src.read_text(encoding="utf-8"))
        canonical = prose(a, a.canonical, "--canonical") or rec["canonical"]
        e.ident = new
        if split_id(old)[0] != split_id(new)[0]:
            put_inside(e, e.get("within") or e.get("part-of"))
        if a.canonical:
            e.name = _keyed(a, canonical)
        # The old name is filed as an alias: `detectors.entity_forms` reads canonicals into
        # the proper-noun dictionary, and without it every page printing the name would
        # report a transcription candidate. Skipped where the entry already lists it, since
        # `parse` refuses a form listed twice.
        filed = ""
        if canonical != rec["canonical"] and rec["canonical"] not in {
                t["form"] for t in rec["aliases"]}:
            e.add(_keyed(a, rec["canonical"]), "", e.marks, note="the book's spelling")
            filed = rec["canonical"]
        others = renamed(old, new, a.root)
        files = {src: None, dst: e.text().replace(f"[[{old}]]", f"[[{new}]]"), **others}
        got = check(a.root, would=of_store(files, a.root))
        if got["errors"]:
            raise ValueError("; ".join(got["errors"][:3]))
        stale = linking(old, a.root)
        # **The pages are rebuilt, never rewritten**, once the store has moved: `tei/` is the
        # generator's.
        pages, rulings = [], 0
        if a.commit:
            was = lay(files)
            try:
                with rulings_db.one_save(a.root) as save:
                    save.wrote(*files)
                    rulings = rulings_db.renamed(a.root, old, new)
            except BaseException:
                lay(was)
                raise
            pages = rebuild(a.root, {old, new}, store, _store(a))
    out(a, {"old": old, "new": new, "canonical": canonical, "filed_as_alias": filed,
            "repointed": len(others), "rulings": rulings,
            "stale_refs": sum(r["links"] for r in stale), "regenerated": len(pages),
            "wrote": bool(a.commit),
            "means": "renamed" if a.commit else "would rename — pass --commit"})
    if others:
        out(a, [{"path": str(p)} for p in others], "repointed", heading=True)
    if stale:
        out(a, [{"ref": f"{stem(r['book'])}-{r['ref']}", "links": r["links"]} for r in stale],
            "pages holding the old ref", heading=True)
    return 0


def run_add(a) -> int:
    from ..entity_batch import file
    rep = file(a.root, [Path(b) for b in a.batches], a.by, a.round_, a.commit)
    out(a, {k: v for k, v in rep.items() if not isinstance(v, list)}, "batch")
    if rep["also"]:
        out(a, rep["also"], "another entry has this spelling too", heading=True)
    if rep["alike"]:
        out(a, rep["alike"], "much like an entry that is there: one thing, or two?", heading=True)
    if rep["read"]:
        out(a, rep["read"], "your batch did not show these: read every line, then file it",
            heading=True)
    if rep["errors"]:
        out(a, [{"error": e} for e in rep["errors"]], "errors", heading=True)
    return 1 if rep["errors"] else 0


def run_describe(a) -> int:
    from ..entity_edit import describe
    rows, errors = describe([Path(t) for t in a.tables], a.root, a.commit)
    out(a, rows, "descriptions")
    if errors:
        out(a, [{"error": e} for e in errors], "errors", heading=True)
    return 1 if errors else 0


def run_open(a) -> int:
    from .. import lacks
    got = lacks.ask(a.root)
    if a.kind:
        out(a, got[a.kind], a.kind)
        return 0
    out(a, [{"kind": k, "open": len(rows), "asks": LACKS[k].asks, "answer": LACKS[k].answer}
            for k, rows in got.items()], "open")
    return 0


def run_approve(a) -> int:
    store, authored = _store(a), cards(a.root)
    named = [str(i) for i in a.idents]
    held = [i for i in named if i.startswith(f"{DISAMBIG}:")]
    if missing := [i for i in held if i not in authored]:
        raise ValueError(f"no account written for {', '.join(missing)}: a card "
                         "file is what holds one (`edition/entities/disambig/`)")
    a.idents = [i for i in named if i not in held]
    ids = _resolve(a, store) if a.idents or not held else []
    rows = []
    for i in [*held, *ids]:
        r = authored[i] if i in held else store[i]
        p = Path(r["path"])
        text = p.read_text(encoding="utf-8")
        new = approve_text(text, a.root)
        if a.commit and new != text:
            p.write_text(new, encoding="utf-8")
        rows.append({"id": i, "by": r["by"], "was": r["review"], "now": "ed",
                     "wrote": bool(a.commit) and new != text})
    out(a, rows)
    if not ids:
        return 0

    # **Approving licenses the rule, so the pages it licenses are brought up to date here**,
    # from the store re-read. An account links nothing, so no page follows one.
    from ..refresh import refresh_pages

    after = _store(a) if a.commit else {
        **store, **{i: {**store[i], "review": "ed", "aliases": [
            {**t, "review": t["review"] if t["of"] else "ed"}
            for t in store[i]["aliases"]]} for i in ids}}
    stale = refresh_pages(a.root, after, ids, write=bool(a.commit))
    if stale:
        # Named without a verb, so the heading reads true in both modes.
        out(a, [{"ref": r} for r in stale], "pages this changes", heading=True)
    return 0


def run_occurrences(a) -> int:
    from ..tei_html import readable

    store = _store(a)
    ids = _resolve(a, store)
    with progress("scanning pages") as tick:
        got = occurrences(ids, readable(a.root), store, a.root, tick=tick)

    out(a, [{"id": i, "linked": len(got[i]["linked"]),
             "unlinked": len(got[i]["unlinked"]),
             "review": store[i]["review"]} for i in ids])
    there, claims = seen(got, store), alias_index(store)
    # A name two entries have links to their card, which is neither's.
    if never := [{"id": i, "form": keyed(t["form"], a.root), "lang": t["lang"],
                  "every_book": not t["text"], "note": t["note"]}
                 for i in ids for t in store[i]["aliases"]
                 if not (t["word"] or t["of"] or t["scope"] == UNPRINTED
                         or t["form"] in there[i] or len(claims[t["form"]]) > 1)]:
        out(a, never, "spellings no page has, but inside a longer name", heading=True)
    for kind in ("linked", "unlinked"):
        rows = [r for i in ids for r in got[i][kind]]
        if rows:
            out(a, with_key(rows, a.root), kind, heading=True)
    return 0
